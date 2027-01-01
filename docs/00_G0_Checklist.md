# 00 · Checklist gerbang G0

Tujuan G0 adalah membuktikan bahwa CPU, `PID_Compact`, HMI, dan ekspor ladder bisa dipakai di laptop ini, **sebelum** logika apa pun ditulis. Project uji ini dibuang setelah selesai.

| ID | Uji | Status |
| --- | --- | --- |
| G0-0 | Lisensi dan persiapan | Lisensi: trial resmi Siemens, habis 3 Januari 2027 (menurut Samuel, 28 Desember 2026) |
| G0-1 | CPU 1511-1 PN dan satu rung di S7-PLCSIM V20 | **LULUS** |
| G0-2 | `PID_Compact` di OB30 | **LULUS** |
| G0-3 | KTP900 Basic membaca dan menulis tag | **LULUS** |
| G0-4 | OPC UA | DICORET (keputusan K3) |
| G0-5 | Ekspor blok LAD ke teks | **LULUS** lewat skrip Openness |

Diuji 25 Desember 2026 langsung di TIA Portal V20. Angka dan bukti ada di [Laporan hasil](#laporan-hasil).

**Aturan main**

- Kerjakan berurutan. G0-2, G0-3, dan G0-5 memakai hasil G0-1.
- Batasi satu gerbang sekitar 1 jam [A]. Jika lewat, berhenti dan catat gejalanya.
- Nama menu bisa sedikit berbeda di instalasimu. Jika berbeda, catat nama yang benar.
- Simpan screenshot di `docs/img/g0/` dengan nama yang disebut di setiap gerbang.
- Selesaikan sebelum lisensi STEP 7 habis, 3 Januari 2027 (9 hari sejak 25 Desember 2026, menurut Samuel).

---

## G0-0 · Lisensi dan persiapan

- [ ] 1. Buka **Automation License Manager**. Cari lisensi **STEP 7 Professional**.
- [ ] 2. Catat jenisnya (*Trial*, *Floating*, *Single*, atau lainnya) dan tanggal habisnya. **Jangan** screenshot nomor lisensi untuk repo.
- [ ] 3. Tutup project batch plant di TIA Portal.
- [ ] 4. Di **S7-PLCSIM Advanced Control Panel**, matikan semua instance yang masih jalan, lalu keluar dari aplikasinya. TIA bisa salah download ke instance itu jika masih hidup.

**Lulus jika:** jenis dan tanggal habis lisensi sudah diketahui.

---

## G0-1 · CPU dan satu rung

### A. Buat project

- [x] 1. Buka TIA Portal V20 dan pindah ke *Project view*.
- [x] 2. *Project* → *New*. Nama: `BoosterPump_G0`. Path: `D:\Kuliah\Portfolio\Booster Pump Station TIA V20\tia`.
      Di proyek batch, membuat project lewat *Portal view* gagal, jadi pakai *Project view*.
- [x] 3. Klik kanan nama project → *Properties* → tab *Protection* → centang **Support simulation during block compilation**.
- [x] 4. *Add new device* → *Controllers* → *SIMATIC S7-1500* → *CPU* → **CPU 1511-1 PN**. Pilih firmware terbaru yang ditawarkan. Nama: `PLC_1`.
- [x] 5. Catat nomor artikel dan versi firmware.
- [x] 6. Jika wizard keamanan PLC muncul, isi seperti ini. Pengaturan ini **hanya untuk simulasi**:

   | Halaman wizard | Pilihan |
   | --- | --- |
   | *Protect confidential PLC configuration data* | Boleh dimatikan untuk project uji. Jika diaktifkan, simpan password di luar repo |
   | *PG/PC and HMI communication* | Biarkan bawaan dulu (hanya komunikasi aman) |
   | *PLC access protection* | Akses penuh tanpa password |

   Password proteksi PLC membuat HMI simulasi gagal terhubung ke S7-PLCSIM.

- [x] 7. `PLC_1` → *Properties* → *PROFINET interface [X1]* → *Ethernet addresses* → IP `192.168.0.1`, subnet mask `255.255.255.0`.

### B. Buat satu rung

- [x] 8. *Program blocks* → *Add new block* → *Data block* → *Global DB*. Nama: `DB_G0`. Isi:

   | Nama | Tipe | Start value |
   | --- | --- | --- |
   | `Start` | Bool | FALSE |
   | `Stop` | Bool | FALSE |
   | `Run` | Bool | FALSE |
   | `Pv` | Real | 3.0 |
   | `Sp` | Real | 4.0 |
   | `Out` | Real | 0.0 |
   | `PidMode` | Int | 3 |
   | `PidModeActivate` | Bool | FALSE |
   | `PidState` | Int | 0 |
   | `PidError` | Bool | FALSE |

- [x] 9. Tambah blok **FB** bernama `FB_G0_Rung`, bahasa **LAD**.
- [x] 10. Gambar satu network start/stop dengan penahan (*seal-in*):
    - Tujuan: `Run` menyala saat `Start` ditekan, dan tetap menyala setelah `Start` dilepas.
    - Kondisi: `Stop` berupa kontak NC di sisi kiri, dekat power rail. Setelah itu `Start` (NO) paralel dengan kontak `Run` (NO). Ujungnya coil `Run`.
    - Alasan: `Stop` ada di jalur utama, jadi selalu menang atas `Start`.
    - Beri judul dan komentar network. Ini dipakai lagi di G0-5.
- [x] 11. Panggil `FB_G0_Rung` di `Main` (OB1). Terima instance DB yang ditawarkan.
- [x] 12. Klik kanan `PLC_1` → *Compile* → *Hardware and software (only changes)*. Target: 0 error.
      Pilihan *rebuild all* untuk keduanya sekaligus tidak ada di V20. Yang ada *Hardware (rebuild all)* dan *Software (rebuild all)*, terpisah.
      Aktifkan ikon segitiga kuning di tab *Compile* supaya warning ikut terlihat.

### C. Simulasikan

- [x] 13. Pilih `PLC_1` di *Project tree* → klik *Start simulation* di toolbar. S7-PLCSIM V20 terbuka dengan workspace baru.
- [x] 14. Di dialog download: *PG/PC interface* = **PLCSIM** → *Start search* → pilih CPU → *Load*. Terima permintaan percaya sertifikat jika muncul.
- [x] 15. Pilih *Start module* atau *Start all*, lalu *Finish*. CPU harus **RUN**.
- [x] 16. Buka `FB_G0_Rung` → *Monitoring on/off* (ikon kacamata).
- [x] 17. Buat watch table `WT_G0` berisi `"DB_G0".Start`, `"DB_G0".Stop`, dan `"DB_G0".Run`. Ubah nilainya, lalu cocokkan:

   | Langkah | `Run` yang diharapkan |
   | --- | --- |
   | `Start` = TRUE | TRUE |
   | `Start` = FALSE | tetap TRUE |
   | `Stop` = TRUE | FALSE |
   | `Stop` = TRUE dan `Start` = TRUE | tetap FALSE |

   Tips dari proyek batch: ketik nilai, klik di luar sel, centang kolom ⚡, lalu **Shift+F9**.

- [x] 18. Kembalikan `Start` dan `Stop` ke FALSE. Simpan screenshot `G0-1_rung.png`.

**Lulus jika:** CPU RUN, rung bisa dimonitor, dan keempat baris tabel cocok.

| Jika gagal | Coba |
| --- | --- |
| *Start simulation* abu-abu | Pilih `PLC_1` dulu, bukan nama project |
| Error blok tidak bisa disimulasikan | Ulangi langkah 3, lalu *Software (rebuild all)* |
| CPU tidak ditemukan | Pastikan instance menyala dan mode komunikasinya *Softbus*. Jika dialog terbuka sebelum instance siap, klik *Cancel*, lalu buka *Download to device* lagi |
| Konflik nama instance | Masih ada instance dari PLCSIM Advanced. Ulangi G0-0 langkah 4 |
| CPU tidak mau RUN atau PLCSIM error | Ganti ke firmware satu versi lebih rendah, compile, dan download ulang. Catat setiap versi yang dicoba |
| Semua firmware gagal | Berhenti dan lapor. Cadangannya PLCSIM Advanced softbus, tetapi hanya selama trial aktif |

---

## G0-2 · `PID_Compact`

`Pv` di sini nilai tetap yang diubah dengan tangan. Tujuannya hanya membuktikan bahwa PID berjalan, belum mengendalikan proses.

- [x] 1. *Add new block* → *Organization block* → **Cyclic interrupt**. Nomor 30, bahasa **LAD** (bawaannya SCL), *Cyclic time* `100000` µs (100 ms).
- [x] 2. Di OB30: *Instructions* → *Technology* → *PID Control* → *Compact PID* → tarik **`PID_Compact`** ke network 1. Beri nama instance DB `PID_G0`.
- [x] 3. Catat versi `PID_Compact` di kolom versi.
- [x] 4. Hubungkan pin:

   | Pin | Tag |
   | --- | --- |
   | `Setpoint` | `"DB_G0".Sp` |
   | `Input` | `"DB_G0".Pv` |
   | `Output` | `"DB_G0".Out` |
   | `Mode` | `"DB_G0".PidMode` |
   | `ModeActivate` | `"DB_G0".PidModeActivate` |
   | `State` | `"DB_G0".PidState` |
   | `Error` | `"DB_G0".PidError` |

   Pakai `Input` (Real), bukan `Input_PER`. Pin `Mode` bisa tersembunyi: klik panah kecil di bawah blok.

- [x] 5. Buka konfigurasi `PID_G0` (ikon di pojok blok):

   | Bagian | Isi |
   | --- | --- |
   | *Controller type* | *Pressure*, satuan bar |
   | *Set Mode to* | *Automatic mode* |
   | *Activate Mode after CPU restart* | Dicentang |
   | *Input / output parameters* | `Input` dan `Output` |
   | *Process value limits* | 0,0 sampai 10,0 bar |
   | *Output value limits* | 0 sampai 100% |
   | *PID Parameters* → *Enable manual entry* | Dicentang, struktur PI, gain `10.0`, waktu integral `5.0` s. *Sampling time* dibiarkan bawaan 1,0 s pada uji ini, padahal OB30 berjalan 100 ms |

- [x] 6. *Compile* → *Hardware and software (only changes)* → *Download to device* → CPU RUN.
- [x] 7. Tambahkan `Pv`, `Sp`, `Out`, `PidMode`, `PidModeActivate`, `PidState`, `PidError`, dan `"PID_G0".ErrorBits` ke `WT_G0`.
- [ ] 8. (Tidak diperlukan pada uji ini) Jika `PidState` belum 3: pastikan `PidMode` = 3, lalu ubah `PidModeActivate` dari FALSE ke TRUE. Perubahan ke TRUE itulah yang mengaktifkan mode.
- [x] 9. Cocokkan:

   | Kondisi | Yang diharapkan |
   | --- | --- |
   | `Pv` = 3.0, `Sp` = 4.0 | `PidState` = 3, `PidError` = FALSE, `Out` naik sekitar 2% per detik sampai 100 |
   | `Pv` = 5.0 | `Out` turun sampai 0 |

   Dasar angka 2% per detik: gain / waktu integral × selisih = 10 / 5 × 1 bar.

- [x] 10. Kembalikan `PidModeActivate` ke FALSE. Ubah CPU ke STOP, lalu RUN. Catat nilai `PidState` setelahnya.
- [x] 11. Simpan screenshot `G0-2_pid.png` yang menampilkan `PidState` = 3.

**Lulus jika:** `PidState` = 3 dan `Out` bergerak ke arah yang benar pada kedua kondisi.

| Jika gagal | Coba |
| --- | --- |
| `PidState` tetap 0 | Pastikan OB30 ikut ter-download dan `PID_Compact` dimonitor aktif. Ulangi langkah 8 |
| `PidError` = TRUE | Catat `ErrorBits` dalam format hex. `16#0001` berarti `Input` di luar batas *process value limits* |
| `Out` diam padahal `PidState` = 3 | Cek pin yang dipakai `Output`, bukan `Output_PER` |
| Tetap gagal | Coba versi `PID_Compact` lain, lalu lapor |

---

## G0-3 · HMI KTP900 Basic

- [x] 1. *Add new device* → *HMI* → *SIMATIC Basic Panel* → 9" → **KTP900 Basic** (varian PN). Pilih versi tertinggi yang ditawarkan. Versi harus 14.0.0.0 atau lebih baru agar bisa disimulasikan. Nama: `HMI_1`.
- [x] 2. Di wizard, pilih koneksi ke `PLC_1`. IP HMI: `192.168.0.2`.
- [x] 3. *Devices & networks* → tab *Connections*: pastikan ada *HMI connection* antara `HMI_1` dan `PLC_1`.
- [x] 4. Di layar awal, tarik dari `DB_G0` (*Details view*) menjadi IO field:

   | Tag | Mode IO field |
   | --- | --- |
   | `"DB_G0".Out` | *Output*, 1 desimal |
   | `"DB_G0".Pv` | *Input/output*, 1 desimal |
   | `"DB_G0".Run` | *Output* |

- [x] 5. *Compile* `HMI_1`. Compile dan download ulang `PLC_1` jika konfigurasinya berubah. Setelah HMI masuk jaringan, pilih *Connection to interface/subnet* = `PN/IE_1` di dialog download.
- [x] 6. Pastikan CPU sudah RUN. Pilih `HMI_1` → *Start simulation*.
- [x] 7. Uji dua arah:

   | Aksi | Yang diharapkan |
   | --- | --- |
   | Ubah `Pv` ke 5.0 di layar HMI | Nilai di `WT_G0` ikut berubah dan `Out` turun |
   | Ubah `Pv` ke 3.0 di `WT_G0` | Nilai di layar HMI ikut berubah dan `Out` naik |

- [x] 8. Simpan screenshot `G0-3_hmi.png`.

**Lulus jika:** nilai tampil dan berubah di kedua arah.

| Jika gagal | Coba |
| --- | --- |
| IO field berisi `####` | Koneksi belum ada. Lanjut ke tiga baris di bawah |
| Koneksi ditolak | `PLC_1` → *Properties* → *Protection & Security* → *Connection mechanisms* → matikan **Only allow secure PG/PC and HMI communication**. Download ulang. Catat apakah ini diperlukan |
| Tetap ditolak | Pastikan PLC tidak punya password proteksi akses |
| Tetap tidak terhubung | Buka *Set PG/PC Interface* di Windows Control Panel → *Access point* `S7ONLINE` → pilih antarmuka **PLCSIM** |
| *Start simulation* tidak jalan | Kirim pesan error lengkap. Simulator yang dipakai TIA adalah *SmartSimulator* 17.0.0.0 (`HMISRT.EXE`), bawaan TIA Portal V20 |

---

## G0-4 · OPC UA

**Dicoret** (keputusan K3). OPC UA sudah masuk lingkup proyek batch plant. Sisa trial PLCSIM Advanced dipakai untuk FAT dan video proyek itu jika memang belum selesai.

---

## G0-5 · Ekspor ladder ke teks

Review ladder bergantung pada file teks di `plc/lad/`. Format SIMATIC SD menghasilkan dua file: `.s7dcl` untuk kode dan `.s7res` untuk komentar. Hanya blok LAD murni yang didukung.

Dokumentasi V20 menjelaskan ekspor lewat **TIA Portal Openness**. Di laptop ini menu ekspor SIMATIC SD **tidak ada** di klik kanan blok, jadi ekspor memakai skrip `plc/tools/Export-Lad.ps1`.

- [x] 1. Buat folder `plc\lad` di folder proyek.
- [x] 2. Klik kanan `FB_G0_Rung` di *Project tree*. Cari menu ekspor yang menyebut *SIMATIC SD* atau *documents*. Simpan screenshot menunya sebagai `G0-5_menu.png`.
- [ ] 3. Jika menunya ada, ekspor ke `plc\lad`. (Tidak berlaku: menunya tidak ada.)
- [x] 4. Jika tidak ada, jalankan skrip Openness. Project harus terbuka di TIA dan bloknya sudah di-compile:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\plc\tools\Export-Lad.ps1 -ProjectName BoosterPump_G0 -Block FB_G0_Rung
   ```

   TIA menampilkan dialog *Openness access*. Periksa nama programnya, lalu pilih **Yes** (sekali), bukan *Yes to all*.

- [x] 5. Buka `.s7dcl` dengan Notepad. Pastikan `Start`, `Stop`, dan `Run` terbaca.
- [x] 6. **Jangan uji impor** di project penting. Impor menimpa blok dengan nama yang sama.

**Lulus jika:** file `.s7dcl` ada di `plc/lad/` dan isinya terbaca. Jika menunya tidak ada, hasilnya "perlu skrip Openness", bukan gagal.

---

## Laporan hasil

Diuji 25 Desember 2026. Semua angka dibaca dari layar TIA, bukan simulasi Python.

```text
G0-0  Lisensi STEP 7: jenis = BELUM DICATAT , habis tanggal = 3 Januari 2027 (menurut Samuel)
G0-1  LULUS . Artikel CPU = 6ES7 511-1AL03-0AB0 , firmware = V4.0
G0-2  LULUS . Versi PID_Compact = V3.0 , State = 3 , ErrorBits = 16#0000_0000
      State setelah STOP lalu RUN = 3
G0-3  LULUS . Versi KTP900 Basic = 17.0.0.0 , perlu legacy communication = tidak
G0-5  LULUS lewat skrip . Menu ekspor yang ada = tidak ada
```

### Hasil terukur

| Gerbang | Kondisi | Hasil | Bukti |
| --- | --- | --- | --- |
| G0-1 | `Start` = 1, lalu 0 | `Run` = 1, tetap 1 | [G0-1_rung.png](img/g0/G0-1_rung.png) |
| G0-1 | `Stop` = 1, lalu `Stop` dan `Start` = 1 | `Run` = 0, tetap 0 | Teramati, tidak disimpan |
| G0-2 | `Pv` 3,0 dan `Sp` 4,0 | `Out` naik sampai 100 | [G0-2_pid.png](img/g0/G0-2_pid.png) |
| G0-2 | `Pv` 5,0 | `Out` 70,2 -> 52,2 dalam sekitar 10 s (kira-kira 2% per detik), lalu 0 | Teramati, tidak disimpan |
| G0-2 | CPU STOP lalu RUN | `PidState` kembali ke 3 tanpa `PidModeActivate` | Teramati, tidak disimpan |
| G0-3 | `Pv` 5,0 ditulis dari HMI | `WT_G0` menampilkan 5,0 dan `Out` turun ke 0 | Teramati, tidak disimpan |
| G0-3 | `Pv` 3,0 dan `Start` = 1 ditulis dari `WT_G0` | HMI menampilkan 3,0, `Run` 1, dan `Out` 21,2 | [G0-3_hmi.png](img/g0/G0-3_hmi.png) |
| G0-5 | Klik kanan `FB_G0_Rung` | Tidak ada menu SIMATIC SD. *Generate source from blocks* abu-abu untuk LAD | [G0-5_menu.png](img/g0/G0-5_menu.png) |
| G0-5 | Skrip Openness | Rung, percabangan, judul, dan komentar network terbaca | [FB_G0_Rung.s7dcl](../plc/lad/FB_G0_Rung.s7dcl) |

### Catatan

- Yang dimatikan, hanya di project uji dan atas izin Samuel: password data rahasia PLC dan proteksi akses PLC. *Only allow secure PG/PC and HMI communication* tetap aktif.
- Compile terakhir 0 error. `PLC_1` punya 1 warning (display CPU tanpa password). `HMI_1` punya 5 warning (tombol template tanpa teks). Keduanya tidak memengaruhi uji.
- *Sampling time* `PID_G0` masih bawaan 1,0 s. Nilai untuk `FB_PressureCtrl` harus ditetapkan di FDS supaya sesuai dengan OB30.
- Belum diuji: ekspor DB dan UDT, impor SIMATIC SD, serta telegram dan perangkat VFD.

## Rujukan

- [S7-PLCSIM Help](https://support.industry.siemens.com/cs/attachments/109817354/PLCSIM_Help_en-US.pdf). File ini edisi **V18 SP1** (02/2023), bukan V20. Dipakai untuk: dukungan PID Control pada S7-1500 (2.5.4), cara mulai simulasi (2.2 dan 3.2), versi HMI minimum (6.10), dan larangan password proteksi (6.18).
- [Ekspor SIMATIC SD di STEP 7 V20](https://docs.tia.siemens.cloud/r/en-us/v20/creating-and-managing-blocks/exporting-and-importing-blocks-in-simatic-sd-format-s7-1200-s7-1500/exporting-and-importing-blocks-in-simatic-sd-format-s7-1200-s7-1500).
- Pengalaman TIA Portal di laptop ini: `..\Liquid Batch Plant TIA V20\README.md`, Tahap 1 sampai Tahap 7.
