"""
scl_interpreter.py - interpreter kecil untuk subset SCL yang dipakai proyek ini.

Tujuan: menjalankan FB_PlantModel.scl yang asli di PC, supaya hasilnya bisa
dibandingkan dengan simulasi acuan. Ini BUKAN pengganti compiler TIA Portal:
syntax checking yang sebenarnya tetap dilakukan TIA Portal saat "Generate
blocks from source" dan "Compile".

Asal: tests/scl_interpreter.py dari proyek Liquid Batch Plant TIA V20.
Tambahan di sini: literal 16# dan T#, VAR RETAIN di DB, SQRT, dan Real dibulatkan ke 32-bit seperti PLC.

Yang didukung: TYPE, DATA_BLOCK, FUNCTION_BLOCK, FUNCTION, IF/ELSIF/ELSE,
CASE, FOR, assignment, panggilan FB/FC dengan parameter bernama,
MIN/MAX/LIMIT/ABS/INT_TO_REAL/REAL_TO_INT, akses bit .%Xn.
"""
import math, re, struct, sys

TOK = re.compile(r"""\s*(?:
 (?P<comment>//[^\n]*|\(\*.*?\*\))|
 (?P<time>T\#\d+(?:ms|s|m|h)\b)|
 (?P<hex>16\#[0-9A-Fa-f_]+)|
 (?P<num>\d+\.\d+(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+|\d+)|
 (?P<str>'[^']*')|
 (?P<qid>"[^"]+")|
 (?P<hid>\#[A-Za-z_]\w*)|
 (?P<bit>%X\d+)|
 (?P<id>[A-Za-z_]\w*)|
 (?P<op>:=|<>|<=|>=|\.\.|[{}()\[\];:,.=<>+\-*/])
)""", re.X | re.S)

def tokenize(s):
    pos = 0; out = []
    while pos < len(s):
        m = TOK.match(s, pos)
        if not m or m.end() == pos:
            if s[pos:].strip() == '': break
            raise SyntaxError("bad char at %r" % s[pos:pos+40])
        pos = m.end()
        k = m.lastgroup; v = m.group(k)
        if k == 'comment': continue
        if k == 'hex': k = 'num'; v = str(int(v[3:].replace('_', ''), 16))
        out.append((k, v))
    return out

class P:
    def __init__(s, toks): s.t = toks; s.i = 0
    def peek(s, o=0): return s.t[s.i+o] if s.i+o < len(s.t) else (None, None)
    def next(s): x = s.t[s.i]; s.i += 1; return x
    def isv(s, v, o=0): k, x = s.peek(o); return x is not None and x.upper() == v.upper() if k == 'id' else x == v
    def eat(s, v):
        k, x = s.next()
        if (x.upper() if k == 'id' else x) != v.upper() if k == 'id' else x != v:
            raise SyntaxError("expected %s got %s near %s" % (v, x, s.t[s.i-5:s.i+5]))
        return x

# ---------------- declarations ----------------
def parse_type(p):
    k, v = p.next()
    if k == 'qid': return ('udt', v.strip('"'))
    u = v.upper()
    if u == 'ARRAY':
        p.eat('['); lo = int(p.next()[1]); p.eat('..'); hi = int(p.next()[1]); p.eat(']'); p.eat('OF')
        return ('array', lo, hi, parse_type(p))
    if u == 'STRING':
        if p.isv('['): p.next(); p.next(); p.eat(']')
        return ('string',)
    if u == 'STRUCT':
        fields = parse_vars(p, 'END_STRUCT'); p.eat(';')
        return ('struct', fields)
    return ('base', u)

def parse_literal(p):
    neg = False
    if p.isv('-'): p.next(); neg = True
    k, v = p.next()
    if k == 'time':
        n, unit = re.match(r'T#(\d+)(\w+)', v).groups()
        return int(n) * {'ms': 0.001, 's': 1.0, 'm': 60.0, 'h': 3600.0}[unit]      # detik
    if k == 'num': x = float(v) if ('.' in v or 'e' in v.lower()) else int(v); return -x if neg else x
    if k == 'str': return v.strip("'")
    if v.upper() == 'TRUE': return True
    if v.upper() == 'FALSE': return False
    raise SyntaxError(v)

def parse_vars(p, end):
    fields = []
    while not p.isv(end):
        name = p.next()[1]
        if p.isv('{'):
            while not p.isv('}'): p.next()
            p.next()
        p.eat(':'); t = parse_type(p); init = None
        if p.isv(':='): p.next(); init = parse_literal(p)
        if t[0] != 'struct': p.eat(';')
        fields.append((name, t, init))
    p.next()
    return fields

class S(dict):
    def __deepcopy__(self, memo):
        n = S()
        for k, v in self.items(): n[k] = deepcopy(v, memo)
        return n

TYPES = {}; BLOCKS = {}; GLOBALS = {}

def default(t, init=None):
    if t[0] == 'base':
        if init is not None: return init
        return False if t[1] == 'BOOL' else (0.0 if t[1] == 'REAL' else 0)
    if t[0] == 'string': return init or ''
    if t[0] == 'array': return {i: default(t[3]) for i in range(t[1], t[2]+1)}
    if t[0] == 'struct': return make_struct(t[1])
    if t[0] == 'udt':
        if t[1] in TYPES: return make_struct(TYPES[t[1]])
        if t[1] in BLOCKS: return make_instance(t[1])
        raise NameError(t[1])

def make_struct(fields):
    s = S()
    for n, t, i in fields: s[n] = default(t, i)
    return s

def make_instance(fbname):
    b = BLOCKS[fbname]; s = S()
    for sec in ('VAR_INPUT', 'VAR_OUTPUT', 'VAR'):
        for n, t, i in b['vars'].get(sec, []): s[n] = default(t, i)
    return s

def parse_block(p):
    kind = p.next()[1].upper()
    name = p.next()[1].strip('"')
    if kind == 'FUNCTION' and p.isv(':'): p.next(); p.next()
    b = {'kind': kind, 'name': name, 'vars': {}, 'const': {}}
    while True:
        if p.isv('{'):
            while not p.isv('}'): p.next()
            p.next(); continue
        if p.isv('VERSION'): p.next(); p.eat(':'); p.next(); continue
        if p.isv('NON_RETAIN'): p.next(); continue
        if p.isv('TITLE'): p.next(); p.eat('='); p.next(); continue
        break
    if kind == 'TYPE':
        t = parse_type(p); TYPES[name] = t[1]; p.eat('END_TYPE'); return
    if kind == 'DATA_BLOCK':
        if p.peek()[0] == 'qid':
            inst = p.next()[1].strip('"'); GLOBALS[name] = make_instance(inst)
        else:
            fields = []
            while p.isv('VAR'):
                p.next()
                if p.isv('RETAIN'): p.next()
                fields += parse_vars(p, 'END_VAR')
            GLOBALS[name] = make_struct(fields)
        p.eat('BEGIN'); body = parse_stmts(p, ('END_DATA_BLOCK',)); p.next()
        for st in body: execute(st, {'#': GLOBALS[name], 'self': S(), 'const': {}, 'blk': name})
        return
    while not p.isv('BEGIN'):
        sec = p.next()[1].upper()
        if sec == 'VAR' and p.isv('CONSTANT'):
            p.next(); vs = parse_vars(p, 'END_VAR')
            for n, t, i in vs: b['const'][n] = i
            continue
        b['vars'][sec] = parse_vars(p, 'END_VAR')
    p.eat('BEGIN')
    b['body'] = parse_stmts(p, ('END_FUNCTION_BLOCK', 'END_FUNCTION'))
    p.next()
    BLOCKS[name] = b

# ---------------- statements ----------------
def parse_stmts(p, ends):
    out = []
    while not any(p.isv(e) for e in ends):
        out.append(parse_stmt(p))
    return out

def parse_stmt(p):
    if p.isv('IF'):
        p.next(); branches = []; c = parse_expr(p); p.eat('THEN')
        body = parse_stmts(p, ('ELSIF', 'ELSE', 'END_IF')); branches.append((c, body))
        els = []
        while True:
            if p.isv('ELSIF'):
                p.next(); c = parse_expr(p); p.eat('THEN'); branches.append((c, parse_stmts(p, ('ELSIF', 'ELSE', 'END_IF'))))
            elif p.isv('ELSE'):
                p.next(); els = parse_stmts(p, ('END_IF',))
            else: break
        p.eat('END_IF'); p.eat(';'); return ('if', branches, els)
    if p.isv('CASE'):
        p.next(); e = parse_expr(p); p.eat('OF'); cases = []; els = []
        while not p.isv('END_CASE'):
            if p.isv('ELSE'):
                p.next(); els = parse_stmts(p, ('END_CASE',)); continue
            labels = [parse_literal(p)]
            while p.isv(','): p.next(); labels.append(parse_literal(p))
            p.eat(':')
            body = []
            while not (p.peek()[0] == 'num' and p.isv(':', 1)) and not p.isv('ELSE') and not p.isv('END_CASE'):
                body.append(parse_stmt(p))
            cases.append((labels, body))
        p.eat('END_CASE'); p.eat(';'); return ('case', e, cases, els)
    if p.isv('FOR'):
        p.next(); v = parse_path(p); p.eat(':='); a = parse_expr(p); p.eat('TO'); b = parse_expr(p)
        p.eat('DO'); body = parse_stmts(p, ('END_FOR',)); p.eat('END_FOR'); p.eat(';')
        return ('for', v, a, b, body)
    path = parse_path(p)
    if p.isv(':='):
        p.next(); e = parse_expr(p); p.eat(';'); return ('assign', path, e)
    if p.isv('('):
        args = parse_args(p); p.eat(';'); return ('call', path, args)
    raise SyntaxError("stmt near %s" % p.t[p.i-3:p.i+5])

def parse_args(p):
    p.eat('('); args = []
    while not p.isv(')'):
        if p.peek()[0] == 'id' and p.isv(':=', 1):
            n = p.next()[1]; p.next(); args.append((n, parse_expr(p)))
        else: args.append((None, parse_expr(p)))
        if p.isv(','): p.next()
    p.eat(')'); return args

def parse_path(p):
    k, v = p.next()
    if k == 'hid': parts = [('local', v[1:])]
    elif k == 'id': parts = [('local', v)]
    elif k == 'qid': parts = [('global', v.strip('"'))]
    else: raise SyntaxError("path %s %s" % (v, p.t[p.i-5:p.i+5]))
    while True:
        if p.isv('.'):
            p.next(); k2, v2 = p.next()
            parts.append(('bit', int(v2[2:])) if k2 == 'bit' else ('m', v2))
        elif p.isv('['):
            p.next(); e = parse_expr(p); p.eat(']'); parts.append(('i', e))
        else: break
    return parts

PREC = [('OR',), ('XOR',), ('AND', '&'), ('=', '<>', '<', '>', '<=', '>='), ('+', '-'), ('*', '/', 'MOD')]
def parse_expr(p, lvl=0):
    if lvl == len(PREC): return parse_unary(p)
    l = parse_expr(p, lvl+1)
    while True:
        k, v = p.peek()
        if v is not None and (v.upper() if k == 'id' else v) in PREC[lvl] and k in ('id', 'op'):
            p.next(); r = parse_expr(p, lvl+1); l = ('bin', v.upper(), l, r)
        else: return l

def parse_unary(p):
    if p.isv('NOT'): p.next(); return ('not', parse_unary(p))
    if p.isv('-'): p.next(); return ('neg', parse_unary(p))
    if p.isv('('): p.next(); e = parse_expr(p); p.eat(')'); return e
    k, v = p.peek()
    if k == 'num': p.next(); return ('lit', float(v) if ('.' in v or 'e' in v.lower()) else int(v))
    if k == 'str': p.next(); return ('lit', v.strip("'"))
    if k == 'id' and v.upper() in ('TRUE', 'FALSE'): p.next(); return ('lit', v.upper() == 'TRUE')
    if k == 'id':
        p.next(); return ('func', v.upper(), parse_args(p))
    return ('path', parse_path(p))

# ---------------- execution ----------------
def resolve(path, ctx, want_parent=False):
    kind, name = path[0]
    if kind == 'local':
        if name in ctx['const']: obj = ctx['const'][name]; return ('val', obj)
        cont = ctx['#'] if name in ctx['#'] else ctx['self']
        if name not in cont: raise NameError('#' + name + ' in ' + ctx.get('blk', '?'))
    else:
        cont = GLOBALS
        if name not in cont: raise NameError(name)
    key = name
    for part in path[1:]:
        if part[0] == 'bit':
            return ('bit', cont, key, part[1])
        cont = cont[key]
        if part[0] == 'm':
            if part[1] not in cont: raise NameError('member ' + part[1] + ' in ' + ctx.get('blk', '?'))
            key = part[1]
        elif part[0] == 'i':
            key = int(ev(part[1], ctx))
            if key not in cont: raise IndexError(key)
        else:
            return ('bit', cont, key, part[1])
    return ('ref', cont, key)

def getv(path, ctx):
    r = resolve(path, ctx)
    if r[0] == 'val': return r[1]
    if r[0] == 'bit': return bool((r[1][r[2]] >> r[3]) & 1)
    return r[1][r[2]]

def setv(path, val, ctx):
    r = resolve(path, ctx)
    if r[0] == 'bit':
        w = r[1][r[2]]; w = (w | (1 << r[3])) if val else (w & ~(1 << r[3])); r[1][r[2]] = w; return
    if r[0] == 'val': raise TypeError('assign const')
    old = r[1][r[2]]
    if isinstance(old, bool): val = bool(val)
    elif isinstance(old, float): val = struct.unpack('f', struct.pack('f', val))[0]
    elif isinstance(old, int) and not isinstance(val, bool):
        if isinstance(val, float): raise TypeError('REAL->INT implicit at %s' % path)
    r[1][r[2]] = val

def ev(e, ctx):
    t = e[0]
    if t == 'lit': return e[1]
    if t == 'path': return getv(e[1], ctx)
    if t == 'not': return not ev(e[1], ctx)
    if t == 'neg': return -ev(e[1], ctx)
    if t == 'bin':
        op = e[1]; a = ev(e[2], ctx)
        if op == 'AND' or op == '&': return bool(a) and bool(ev(e[3], ctx))
        if op == 'OR': return bool(a) or bool(ev(e[3], ctx))
        b = ev(e[3], ctx)
        return {'XOR': lambda: bool(a) != bool(b), '=': lambda: a == b, '<>': lambda: a != b,
                '<': lambda: a < b, '>': lambda: a > b, '<=': lambda: a <= b, '>=': lambda: a >= b,
                '+': lambda: a + b, '-': lambda: a - b, '*': lambda: a * b,
                '/': lambda: (a / b if isinstance(a, float) or isinstance(b, float) else int(a / b)),
                'MOD': lambda: a % b}[op]()
    if t == 'func':
        n = e[1]; a = {k: ev(x, ctx) for k, x in e[2]}
        if n == 'MIN': return min(a['IN1'], a['IN2'])
        if n == 'MAX': return max(a['IN1'], a['IN2'])
        if n == 'LIMIT': return min(max(a['IN'], a['MN']), a['MX'])
        if n == 'SQRT': return math.sqrt(ev(e[2][0][1], ctx))
        if n == 'ABS': return abs(ev(e[2][0][1], ctx))
        if n == 'INT_TO_REAL': return float(ev(e[2][0][1], ctx))
        if n == 'REAL_TO_INT':
            v = ev(e[2][0][1], ctx); r = int(math.floor(v + 0.5)) if v >= 0 else -int(math.floor(-v + 0.5))
            if r > 32767 or r < -32768: raise OverflowError(v)
            return r
        raise NameError('func ' + n)
    raise ValueError(t)

def execute(st, ctx):
    t = st[0]
    if t == 'assign': setv(st[1], ev(st[2], ctx), ctx)
    elif t == 'if':
        for c, body in st[1]:
            if ev(c, ctx):
                for s in body: execute(s, ctx)
                return
        for s in st[2]: execute(s, ctx)
    elif t == 'case':
        v = ev(st[1], ctx)
        for labels, body in st[2]:
            if v in labels:
                for s in body: execute(s, ctx)
                return
        for s in st[3]: execute(s, ctx)
    elif t == 'for':
        a = ev(st[2], ctx); b = ev(st[3], ctx)
        for i in range(a, b+1):
            setv(st[1], i, ctx)
            for s in st[4]: execute(s, ctx)
    elif t == 'call': call(st[1], st[2], ctx)

def call(path, args, ctx):
    kind, name = path[0]
    if kind == 'global' and len(path) == 1 and name in BLOCKS and BLOCKS[name]['kind'] == 'FUNCTION':
        return run_block(BLOCKS[name], None, {})
    inst = getv(path, ctx)
    # find FB type of the instance
    fbname = inst['__fb']
    b = BLOCKS[fbname]
    inouts = {}
    for n, x in args:
        sec = [s for s in b['vars'] if any(v[0] == n for v in b['vars'][s])]
        if not sec: raise NameError('param %s of %s' % (n, fbname))
        if sec[0] == 'VAR_IN_OUT':
            r = resolve(x[1], ctx); inouts[n] = r
        else:
            val = ev(x, ctx)
            if isinstance(val, S): val = deepcopy(val)
            inst[n] = val
    run_block(b, inst, inouts)

from copy import deepcopy
def run_block(b, inst, inouts):
    loc = S()
    for n, t, i in b['vars'].get('VAR_TEMP', []): loc[n] = default(t, i)
    for n, r in inouts.items():
        loc[n] = r[1][r[2]]  # by reference for structs
    ctx = {'#': loc, 'self': inst if inst is not None else S(), 'const': b['const'], 'blk': b['name']}
    for s in b['body']: execute(s, ctx)
    for n, r in inouts.items():
        r[1][r[2]] = loc[n]

def tag_instances(obj, fbname=None):
    pass

def load(path):
    toks = tokenize(open(path, encoding='utf-8').read())
    p = P(toks)
    while p.i < len(p.t): parse_block(p)

_orig_make_instance = make_instance
def make_instance(fbname):
    s = _orig_make_instance(fbname); s['__fb'] = fbname; return s
