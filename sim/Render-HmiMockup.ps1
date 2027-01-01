# Menggambar rancangan layar HMI dari docs/05_HMI_Objects.csv ke docs/img/hmi/rancangan_*.png
# Ini gambar rancangan, bukan screenshot HMI. Grafis diambil dari pustaka bawaan TIA Portal.
param(
    [string]$Zip = 'C:\Program Files\Siemens\Automation\Portal V20\Lib\Graphics\Graphics_All.zip',
    [int]$Scale = 2
)
Add-Type -AssemblyName System.Drawing, System.IO.Compression.FileSystem
$root = Split-Path $PSScriptRoot
$ci = [Globalization.CultureInfo]::InvariantCulture
$objs = Import-Csv "$root\docs\05_HMI_Objects.csv" -Encoding UTF8
$arc = [IO.Compression.ZipFile]::OpenRead($Zip)
$img = @{}
function Get-Emf([string]$rel) {
    if (-not $img[$rel]) {
        $e = $arc.GetEntry("Equipment/Automation [EMF]/$rel")
        if (-not $e) { throw "Grafis tidak ada: $rel" }
        $ms = New-Object IO.MemoryStream; $st = $e.Open(); $st.CopyTo($ms); $st.Dispose(); $ms.Position = 0
        $img[$rel] = [Drawing.Image]::FromStream($ms)
    }
    $img[$rel]
}
function Get-Color([string]$hex) { [Drawing.ColorTranslator]::FromHtml("#$hex") }

foreach ($grp in $objs | Group-Object screen) {
    $bmp = New-Object Drawing.Bitmap (800 * $Scale), (480 * $Scale)
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.ScaleTransform($Scale, $Scale); $g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAlias'
    $g.InterpolationMode = 'HighQualityBicubic'; $g.Clear((Get-Color 'D4D6D8'))
    foreach ($o in $grp.Group) {
        if ($o.mock -eq 'hide') { continue }
        $x = [single]$o.x; $y = [single]$o.y; $w = [single]$o.w; $h = [single]$o.h
        $st = @{ fg = '202020'; s = '9'; a = 'l' }
        foreach ($p in $o.style -split ';') { if ($p) { $k, $v = $p -split '='; $st[$k] = if ($v) { $v } else { $true } } }
        $rect = New-Object Drawing.RectangleF $x, $y, $w, $h
        $pen = New-Object Drawing.Pen (Get-Color '7A7F85'), 1
        switch ($o.type) {
            'Graphic' { $g.DrawImage((Get-Emf $o.content), $x, $y, $w, $h) }
            'Button' {
                $c = if ($st.bg) { Get-Color $st.bg } else { Get-Color 'C4C7CB' }
                $c1 = [Drawing.Color]::FromArgb([math]::Min(255, $c.R + 28), [math]::Min(255, $c.G + 28), [math]::Min(255, $c.B + 28))
                $br = New-Object Drawing.Drawing2D.LinearGradientBrush $rect, $c1, $c, 90
                $g.FillRectangle($br, $rect); $g.DrawRectangle($pen, $x, $y, $w, $h)
            }
            'Bar' {
                $g.FillRectangle((New-Object Drawing.SolidBrush (Get-Color '30353A')), $rect)
                $f = [single]::Parse($o.mock, $ci); $g.FillRectangle((New-Object Drawing.SolidBrush (Get-Color '29B6F6')), $x + 2, $y + 2 + ($h - 4) * (1 - $f), $w - 4, ($h - 4) * $f)
            }
            'Trend' {
                $g.FillRectangle([Drawing.Brushes]::White, $rect); $g.DrawRectangle($pen, $x, $y, $w, $h)
                $f = New-Object Drawing.Font 'Segoe UI', (7 * 96 / 72), ([Drawing.FontStyle]::Regular), ([Drawing.GraphicsUnit]::Pixel)
                $px = $x + 24; $pw = $w - 54; $py = $y + 10; $ph = $h - 30
                $grid = New-Object Drawing.Pen (Get-Color 'DDDFE1'), 1
                foreach ($i in 0..3) {
                    $yy = $py + $ph * $i / 3; $g.DrawLine($grid, $px, $yy, $px + $pw, $yy)
                    $g.DrawString(@('6', '4', '2', '0')[$i], $f, [Drawing.Brushes]::Black, $x + 6, $yy - 6)
                    $g.DrawString(@('100', '67', '33', '0')[$i], $f, [Drawing.Brushes]::Black, $px + $pw + 4, $yy - 6)
                }
                $g.DrawString('bar', $f, [Drawing.Brushes]::Black, $x + 3, $y + $h - 14); $g.DrawString('%', $f, [Drawing.Brushes]::Black, $px + $pw + 6, $y + $h - 14)
                $g.DrawString('120 s', $f, [Drawing.Brushes]::Black, $px + $pw / 2 - 12, $y + $h - 14)
                $curves = @(@('8A5A00', 0, @(.8, .8, .8, .84, .9, .88, .88)), @('7B1FA2', 0, @(0, 0, 0, 0, 0, 0, 0)), @('202020', 1, @(.667, .667, .667, .667, .667, .667, .667)), @('1565C0', 0, @(.667, .667, .667, .61, .65, .668, .667)))
                foreach ($c in $curves) {
                    $pt = for ($i = 0; $i -lt 7; $i++) { New-Object Drawing.PointF ($px + $pw * $i / 6), ($py + $ph * (1 - $c[2][$i])) }
                    $pn = New-Object Drawing.Pen (Get-Color $c[0]), 1.6; if ($c[1]) { $pn.DashStyle = 'Dash' }
                    $g.DrawLines($pn, [Drawing.PointF[]]$pt)
                }
            }
            'AlarmView' {
                $g.FillRectangle([Drawing.Brushes]::White, $rect); $g.DrawRectangle($pen, $x, $y, $w, $h)
                $f = New-Object Drawing.Font 'Segoe UI', 14, ([Drawing.FontStyle]::Regular), ([Drawing.GraphicsUnit]::Pixel)
                $cx = 8, 110, 200, 290, 350
                $g.FillRectangle((New-Object Drawing.SolidBrush (Get-Color 'C4C7CB')), $x, $y, $w, 26)
                $tbl = @(@('Kelas', 'Waktu', 'Tanggal', 'Status', 'Alarm', 'C4C7CB'),
                    @('Kritis', '10:23:58', '25/12/2026', 'I', 'A01 E-stop aktif', 'F6C7C7'),
                    @('Tinggi', '10:21:12', '25/12/2026', 'IA', 'A03 VFD P-101B fault', 'FFE0B2'),
                    @('Peringatan', '10:20:40', '25/12/2026', 'I', 'A17 Level tangki rendah', 'FFF6C4'),
                    @('Info', '09:05:10', '25/12/2026', 'I', 'A19 Jam operasi mencapai batas servis', 'FFFFFF'))
                for ($r = 0; $r -lt 5; $r++) {
                    $g.FillRectangle((New-Object Drawing.SolidBrush (Get-Color $tbl[$r][5])), $x + 1, $y + 1 + 26 * $r, $w - 2, 25)
                    for ($c = 0; $c -lt 5; $c++) { $g.DrawString($tbl[$r][$c], $f, [Drawing.Brushes]::Black, $x + $cx[$c], $y + 4 + 26 * $r) }
                }
            }
            'AlarmInd' {
                $g.FillRectangle((New-Object Drawing.SolidBrush (Get-Color '30353A')), $rect)
                $g.FillPolygon((New-Object Drawing.SolidBrush (Get-Color 'FFD84D')), [Drawing.PointF[]]@((New-Object Drawing.PointF ($x + $w / 2), ($y + 6)), (New-Object Drawing.PointF ($x + 5), ($y + 31)), (New-Object Drawing.PointF ($x + $w - 5), ($y + 31))))
                $rect = New-Object Drawing.RectangleF $x, ($y + 34), $w, ($h - 34); $st.fg = 'FFFFFF'; $st.b = $true; $st.a = 'c'
            }
            default { if ($st.bg) { $g.FillRectangle((New-Object Drawing.SolidBrush (Get-Color $st.bg)), $rect) }; if ($st.line -or $o.type -like 'IO*') { $g.DrawRectangle($pen, $x, $y, $w, $h) } }
        }
        $txt = if ($o.type -in 'Text', 'Button') { $o.content } elseif ($o.type -in 'IO', 'IOin', 'Sym', 'Clock', 'AlarmInd') { $o.mock } else { '' }
        if ($txt) {
            $style = if ($st.b) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }
            $f = New-Object Drawing.Font 'Segoe UI', ([single]::Parse($st.s, $ci) * 96 / 72), $style, ([Drawing.GraphicsUnit]::Pixel)
            $sf = New-Object Drawing.StringFormat; $sf.LineAlignment = 'Center'; $sf.FormatFlags = 'NoWrap'
            $sf.Alignment = if ($o.type -eq 'Button' -or $st.a -eq 'c') { 'Center' } elseif ($st.a -eq 'r') { 'Far' } else { 'Near' }
            if ($g.MeasureString($txt, $f).Width -gt $rect.Width + 2) { Write-Warning "$($o.screen).$($o.name): teks lebih lebar dari kotaknya" }
            $g.DrawString($txt, $f, (New-Object Drawing.SolidBrush (Get-Color $st.fg)), $rect, $sf)
        }
    }
    $out = "$root\docs\img\hmi\rancangan_$($grp.Name.ToLower()).png"
    $bmp.Save($out); $g.Dispose(); $bmp.Dispose(); "$out"
}
$arc.Dispose()
