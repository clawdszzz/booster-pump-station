# 05 · Spesifikasi HMI

Panel: **KTP900 Basic** PN, 9", 800 x 480 piksel, WinCC Basic V20. Tiga layar: Overview, Pompa, dan Alarm (K4). Gaya visual mengikuti K22.

**Versi dokumen:** 1.2 · 27 Desember 2026 · **Status:** v1.0 disetujui Samuel. Layar sudah dibuat di TIA (compile 0 error, 0 warning) dan lulus uji H1-H13 di simulator. v1.2 menambah teks status level di tangki, diminta Samuel pada 27 Desember 2026. Lima penyimpangan dari v1.0 (P1-P5, bagian 9) disetujui Samuel pada 27 Desember 2026. FAT T01-T34 dijalankan pada 28 Desember 2026 dan lulus. Temuan tentang tombol HMI sudah diperbaiki di PLC pada hari yang sama, tanpa mengubah HMI (bagian 7).

| File | Isi |
| --- | --- |
| [05_HMI_Objects.csv](05_HMI_Objects.csv) | Semua objek per layar: posisi, ukuran, tag, animasi, dan event |
| [05_HMI_Tags.csv](05_HMI_Tags.csv) | 68 tag HMI: tipe, waktu baca, dan batas nilai |
| [04_Alarm_List.csv](04_Alarm_List.csv) | Teks, bit, dan prioritas 23 alarm |
| `sim/hmi_layout.py` | Sumber kedua CSV di atas. Ubah di sini, bukan di CSV |
| `sim/Render-HmiMockup.ps1` | Menggambar rancangan layar dari CSV objek |

## 1. Prinsip

- HMI tidak berisi logika kontrol. Semua syarat dan batas diperiksa PLC. Batas di HMI hanya membantu operator.
- HMI hanya menulis ke `DB_Hmi`. Tidak ada tombol bypass interlock.
- Setiap warna punya teks. Setiap angka punya nama dan satuan.
- **PLC tidak diubah.** Semua tampilan memakai tag yang sudah ada.

## 2. Batas panel

| Batas | KTP900 Basic | Dipakai |
| --- | --- | --- |
| Objek per layar | 100 | Overview 86, Pompa 82, Alarm 12 |
| Tag per layar | 100 | Overview 33, Pompa 41, Alarm 3 |
| Tag HMI | 800 | 68 |
| Discrete alarm | 1000 | 23 |
| Panjang teks alarm | 80 karakter | 47 |
| Trend | 25 | 4 |
| Script | Tidak ada | - |

Sumber: [M5]. Semua jenis objek yang dipakai tersedia di KTP900 Basic [M6]. EMF bisa diimpor, maksimum 4 MB per file [M7]. Panel Basic tidak punya fungsi popup [M8], sesuai K4.

Akibat tidak ada script: satu animasi hanya bisa membaca satu tag. Warna pompa karena itu memakai lapisan gambar (bagian 4).

## 3. Layar

Gambar `rancangan_…` dibuat dari CSV objek dan nilainya contoh. Gambar di `img/tahap6/` adalah screenshot simulator HMI yang tersambung ke PLCSIM.

### Overview

![Overview saat RUNNING di simulator](img/tahap6/overview_running.jpg)

[Rancangan](img/hmi/rancangan_overview.png)

- **Pesan** muncul di atas tombol Start selama 5 s (`MsgTime`):

| Tag | Teks |
| --- | --- |
| `StartRejected` | Start ditolak. Lihat syarat start yang KURANG di kanan. |
| `ChgRejected` | Changeover ditolak. Perlu state RUNNING dan standby siap. |
| `ChgActive` | Changeover sedang berjalan (selama aktif) |

- **Syarat start** selalu tampil. Baris yang belum terpenuhi menjadi kuning dan berisi "KURANG".
- **Sinyal rusak:** kotak merah "SINYAL RUSAK" menutup angkanya, karena PLC menahan nilai terakhir (U5).
- **Status level** tampil di bawah gambar tangki. Pada level normal tidak ada teks. "LEVEL KRITIS" menutup "LEVEL RENDAH":

| Teks | Latar | Tag | Muncul | Hilang |
| --- | --- | --- | --- | --- |
| LEVEL RENDAH | Kuning | `LT101.L` | <= 0,8 m | 0,05 m di atasnya |
| LEVEL KRITIS | Merah | `LT101.LL` | <= 0,3 m | Di atas 0,6 m, sama dengan A16 |

- Teks ini muncul tanpa delay alarm, jadi bisa lebih dulu 1 s (A16) atau 5 s (A17) dari daftar alarm.
- **Tren** tetap terisi setelah pindah layar dan kembali. Dicek di simulator dengan jeda sekitar 20 s. Di panel nyata belum diverifikasi.
- Saat stasiun berhenti, teks Duty menunjukkan pompa yang terakhir menjadi duty.

### Pompa

![Layar Pompa di simulator, A dalam mode Manual](img/tahap6/H8_pompa_manual.jpg)

[Rancangan](img/hmi/rancangan_pompa.png). Di screenshot ini ikon alarm masih di posisi lama.

- Tombol Start dan Stop manual hanya muncul jika mode pompa Manual.
- Pompa selalu berhenti saat mode dipindah (U4). Memindah duty ke Manual saat RUNNING memicu takeover (K2).

### Alarm

![Layar Alarm di simulator](img/tahap6/H9_A01_A02.jpg)

[Rancangan](img/hmi/rancangan_alarm.png)

- Daftar hanya memuat alarm yang masih aktif di PLC (*Pending alarms*).
- Baris yang dipilih selalu biru, sehingga warna kelasnya tertutup. Baris teratas terpilih otomatis.
- Tombol Acknowledge menandai alarm "sudah dilihat" di HMI **dan** mematikan sirine lewat `CmdAck`. Tombol bawaan *Alarm view* disembunyikan, karena tombol itu tidak mematikan sirine.

## 4. Warna dan status pompa

Empat gambar ditumpuk di posisi yang sama. Lapis yang lebih bawah di tabel tampil paling depan.

| Lapis | Gambar | Terlihat jika | Teks |
| --- | --- | --- | --- |
| 1 | Abu-abu | Selalu | Berhenti, siap |
| 2 | Kuning | `Available` = 0 | Berhenti, tidak siap |
| 3 | Hijau | `Running` = 1 | Jalan |
| 4 | Merah | `Fault` = 1 | FAULT |

"Siap" berarti bisa dipakai stasiun di mode Auto. Pompa berhenti dalam mode Manual atau Out of Service, atau saat ada interlock, berwarna kuning.

| Grafis | File di *Equipment/Automation [EMF]* |
| --- | --- |
| Pompa | `Pumps/HorizontalPumpLeft2_grey`, `_yellow`, `_green`, `_red` |
| Tangki | `Tanks/Tank_tall_light` |
| Pipa | `Pipes/Pipe_horizontal_light`, `Pipe_vertical_light`, `90_degree_bend_1`, `_2`, `_4`, `Pipe_tee_down_light`, `Pipe_tee_left_light` |

## 5. Text list

| Nama | Tipe | Isi |
| --- | --- | --- |
| `TL_State` | Value/Range | 0 State: STOPPED · 10 State: STARTING · 20 State: RUNNING · 30 State: TAKEOVER · 90 State: FAULT |
| `TL_DutyA` | Bit (0, 1) | 0 Duty · 1 Standby |
| `TL_DutyB` | Bit (0, 1) | 0 Standby · 1 Duty |
| `TL_PermAlarm` | Bit (0, 1) | Tidak ada alarm kritis: 0 KURANG · 1 OK |
| `TL_PermEStop` | Bit (0, 1) | E-stop sehat: 0 KURANG · 1 OK |
| `TL_PermLocalStop` | Bit (0, 1) | Tombol stop panel lepas: 0 KURANG · 1 OK |
| `TL_PermLevel` | Bit (0, 1) | Level di atas 0,6 m: 0 KURANG · 1 OK |
| `TL_PermPump` | Bit (0, 1) | Ada pompa tersedia: 0 KURANG · 1 OK |
| `TL_StbyAvail` | Bit (0, 1) | Pompa standby siap: 0 KURANG · 1 OK |
| `TL_FltVfd` | Bit (0, 1) | VFD: 0 OK · 1 FAULT |
| `TL_FltStart` | Bit (0, 1) | Start: 0 OK · 1 FAULT |
| `TL_FltDev` | Bit (0, 1) | Deviasi kecepatan: 0 OK · 1 FAULT |
| `TL_FltBreaker` | Bit (0, 1) | Breaker: 0 OK · 1 TERBUKA |
| `TL_FltComm` | Bit (0, 1) | Komunikasi: 0 OK · 1 PUTUS |
| `TL_Inhibited` | Bit (0, 1) | Switch-on inhibited: 0 tidak · 1 ya |
| `TL_Interlock` | Bit (0, 1) | Interlock stasiun: 0 tidak · 1 AKTIF |
| `TL_Horn` | Bit (0, 1) | Sirine: 0 mati · 1 BUNYI |

Nama di depan titik dua ditulis lengkap di setiap baris text list, contoh "VFD: OK" dan "VFD: FAULT".

## 6. Alarm

23 discrete alarm. *Trigger tag* `DB_Alarms.Word1` atau `Word2`, *trigger bit* sesuai kolom `bit`. Teks memakai awalan ID, contoh "A01 E-stop aktif".

| Kelas | Alarm | Perlu acknowledge di HMI | Latar |
| --- | --- | --- | --- |
| Kritis | A01, A08, A09, A10, A12, A15, A16 | Ya | Merah muda |
| Tinggi | A02-A07, A20-A23 | Ya | Jingga muda |
| Peringatan | A11, A13, A14, A17, A18 | Tidak | Kuning muda |
| Info | A19 | Tidak | Putih |

- Semua alarm Kritis dan Tinggi ada di `Alarm_group_1`, jadi satu acknowledge berlaku untuk semuanya.
- Tombol **Reset** juga menjalankan `AlarmViewAcknowledgeAlarm`, lalu `SetBit` `CmdReset`. Di PLC, Reset juga sekaligus acknowledge (FDS bagian 13). Tanpa ini, ikon alarm tetap berkedip dengan angka 0 setelah Reset.
- Fungsi itu butuh *Alarm view* di layar yang sama. Karena itu Overview punya satu daftar pembantu (kelas Kritis dan Tinggi) yang tertutup panel "Syarat start". Jangan dihapus.
- Ikon alarm di header menampilkan jumlah alarm. Layar Alarm dibuka lewat tombol navigasi.
- Warna kelas hanya tampil jika *Runtime settings → Alarms → Alarm class colors* aktif.
- Waktu alarm memakai jam HMI, bukan jam PLC.

## 7. Tombol dan input

| Objek | Fungsi | Tag |
| --- | --- | --- |
| Start, Stop, Changeover, Reset, Acknowledge | `SetBit` pada *Click* | `DB_Hmi.Cmd…` |
| Start manual, Stop manual, Nolkan jam servis | `SetBit` pada *Click* | `DB_Hmi.ManStart…`, `ManStop…`, `ServiceReset…` |
| Auto, Manual, Out of Service | `SetTag` = 1, 2, atau 3 | `DB_Hmi.ModeA` / `ModeB` |
| Setpoint tekanan | Batas tag 3,5-4,5 | `DB_Hmi.PressSp` |
| Kecepatan manual | Batas tag 50-100 | `DB_Hmi.ManSpeedA/B` |

HMI tidak memakai `ResetBit`. PLC yang menghapus bit setelah dibaca, jadi tombol yang dilepas cepat tetap terbaca.

**Temuan FAT, sudah diperbaiki:** 2 dari 61 tekanan Start tidak sampai ke logika. PLC sekarang membaca setiap bit satu kali di awal siklus (`FC_HmiCmd`), dan 200 dari 200 tekanan terbaca. Rincian: [06_FAT_Test_Plan.md](06_FAT_Test_Plan.md) bagian 7.

## 8. Urutan pembuatan di TIA

- [x] 1. *Add new device* → *HMI* → **KTP900 Basic** PN, nama `HMI_1`, IP `192.168.0.2`, *HMI connection* ke `PLC_1`. Caranya sama dengan G0-3.
- [x] 2. **Uji grafis dulu.** Taruh satu pompa EMF, satu pipa, dan satu tangki di layar kosong. Compile, lalu jalankan simulasi. Jika gambarnya rusak, berhenti dan laporkan sebelum membuat layar lain.
- [x] 3. Buat tag HMI sesuai `05_HMI_Tags.csv`.
- [x] 4. Buat text list bagian 5, kelas alarm, dan 23 discrete alarm.
- [x] 5. Template: header. Lalu layar Overview, Pompa, dan Alarm sesuai `05_HMI_Objects.csv`.
- [x] 6. Compile. Target 0 error.
- [x] 7. Jalankan simulasi HMI dengan PLCSIM, lalu uji H1-H12.
- [x] 8. FAT T01-T34 lengkap, dengan tombol HMI sebagai sumber perintah.

## 9. Uji HMI

**Hasil: 13 uji cocok.** Dijalankan di simulator (H1-H12 pada 25 Desember 2026, H13 pada 27 Desember 2026) bersama PLCSIM. Nilai dibandingkan dengan `WT_Stasiun` dan `WT_Setelan`. Ini uji HMI, bukan FAT. Hasil T01-T34 ada di [06_FAT_Test_Plan.md](06_FAT_Test_Plan.md).

| ID | Uji | Langkah | Kriteria lulus | Status |
| --- | --- | --- | --- | --- |
| H1 | Navigasi dan koneksi | Buka ketiga layar | Semua nilai tampil, tidak ada `#####` | COCOK ([bukti](img/tahap6/pompa_auto.jpg)) |
| H2 | Warna pompa | Berhenti, jalan, `FaultVfdA`, lalu mode Out of Service | Abu-abu, hijau, merah, kuning, dan teksnya sesuai bagian 4 | COCOK. Kuning juga muncul saat E-stop |
| H3 | Nilai proses | Bandingkan dengan watch table saat RUNNING | Tekanan, flow, level, kecepatan, dan jam sama | COCOK. Jam dicek dengan nilai sementara: 90000 s tampil 25 h, 45000 s tampil 12 h. Nilai lalu dikembalikan |
| H4 | Sinyal rusak | `BreakFT101` = 1, lalu 0 | "SINYAL RUSAK" menutup flow, lalu hilang | COCOK ([bukti](img/tahap6/H4_sinyal_rusak.jpg)) |
| H5 | Start ditolak | `EStopOk` = 0, tekan Start | Pesan tampil sekitar 5 s, baris E-stop dan alarm kritis "KURANG" | COCOK ([bukti](img/tahap6/H5_start_ditolak.jpg)) |
| H6 | Changeover ditolak | Tekan Changeover saat standby fault | Pesan tampil, "Pompa standby siap: KURANG" | COCOK ([bukti](img/tahap6/H6_changeover_ditolak.jpg)) |
| H7 | Batas setpoint | Isi 5,0 dan 3,0, lalu 4,2 | 5,0 dan 3,0 ditolak HMI. 4,2 masuk ke PLC | COCOK. Tekanan mengikuti ke 4,20 bar ([bukti](img/tahap6/H7_batas_setpoint.jpg)) |
| H8 | Mode dan manual | A ke Manual, isi 90 %, Start, Stop | Tombol manual muncul, A mengikuti perintah | COCOK ([bukti](img/tahap6/H8_pompa_manual.jpg)) |
| H9 | Alarm muncul | Picu A01, A02, A17, dan A19 bergantian | Teks, kelas, dan warna benar. Jumlah di header benar | COCOK setelah perbaikan 1 dan 2 ([A01, A02](img/tahap6/H9_A01_A02.jpg), [A17, A19](img/tahap6/H9_A17_A19.jpg)) |
| H10 | Acknowledge | Tekan Acknowledge saat A01 aktif | Sirine mati, status alarm berubah, alarm tetap ada | COCOK. Status `I` menjadi `IA` |
| H11 | Reset | Hilangkan penyebab, tekan Reset | Daftar alarm kosong, state STOPPED | COCOK setelah perbaikan 3, dengan dan tanpa acknowledge lebih dulu |
| H12 | Tren | RUNNING, `Demand` 10 -> 20 | Empat kurva bergerak, skala kiri 0-6 bar dan kanan 0-100 % | COCOK ([Speed B](img/tahap6/H12_tren.jpg), [Speed A](img/tahap6/overview_running.jpg)) |
| H13 | Status level | `ForceLevel` 2,0 -> 0,7 -> 0,2 -> 0,5 -> 0,7 -> 2,0 | Kosong, RENDAH, KRITIS, KRITIS, RENDAH, kosong | COCOK, stasiun STOPPED ([rendah](img/tahap6/H13_level_rendah.jpg), [kritis](img/tahap6/H13_level_kritis.jpg)) |

Setelah H13, ikon alarm tetap tampil dengan angka 0 sampai Reset ditekan. Ini sesuai rancangan: A16 hilang otomatis, tetapi tetap perlu acknowledge.

Perbaikan selama uji:

| # | Temuan | Perbaikan |
| --- | --- | --- |
| 1 | Warna kelas tidak tampil | *Alarm class colors* diaktifkan |
| 2 | Kolom Kelas terpotong ("K...") | Kolom dilebarkan |
| 3 | Setelah Reset tanpa acknowledge, ikon tetap berkedip dengan angka 0 | Reset ikut meng-acknowledge lewat daftar pembantu |

H9 (A01, A02), H10, dan H11 diulang setelah perbaikan. H4-H6 dan H12 tidak diulang, karena objeknya tidak berubah.

### Penyimpangan dari v1.0

**Disetujui Samuel pada 27 Desember 2026.** P1-P4 disebabkan batas WinCC Basic.

| # | v1.0 | Yang dibuat | Alasan |
| --- | --- | --- | --- |
| P1 | Ikon alarm membuka layar Alarm | Ikon hanya tampilan. Layar dibuka lewat navigasi | *Alarm indicator* hanya menawarkan `ShowAlarmWindow`, yaitu popup (K4) |
| P2 | Ikon di kanan teks State | Ikon di kiri teks State, tinggi 53 piksel | Ukuran ikon tetap. Daftar alarm turun 14 piksel supaya tidak tertutup |
| P3 | `AcknowledgeAlarm` per kelas | `AlarmViewAcknowledgeAlarm` dan satu grup alarm | `AcknowledgeAlarm` tidak ada di KTP900 Basic |
| P4 | Overview 83 objek | 84 objek, dengan daftar alarm pembantu yang tersembunyi | Syarat P3 untuk tombol Reset |
| P5 | Urutan kolom: tanggal, waktu, status, kelas, teks | Kelas, waktu, tanggal, status, alarm | Kelas alarm terbaca lebih dulu. Isi kolomnya sama |

## 10. Keputusan U28-U33

Disetujui Samuel pada 25 Desember 2026.

| ID | Keputusan | Alasan |
| --- | --- | --- |
| U28 | Warna pompa memakai empat lapis gambar (bagian 4). Kuning = berhenti dan tidak siap [A] | Tidak perlu mengubah PLC. K22 belum menetapkan kapan warna kuning muncul |
| U29 | Reset juga meng-acknowledge alarm di HMI. Kelas Peringatan dan Info tidak perlu acknowledge [A] | Daftar alarm HMI selalu sama dengan PLC |
| U30 | Panel "Syarat start" selalu tampil di Overview | Operator tahu yang kurang sebelum menekan Start |
| U31 | Tren memakai kecepatan aktual A dan B, rentang 120 s [A] | `AutoSpeed` bernilai 70 % walaupun pompa berhenti. Takeover terlihat jelas dengan dua kurva |
| U32 | Tidak ada login dan tidak ada dialog konfirmasi [A] | Proyek simulasi, dan tidak ada password di repo. Pada panel nyata, mode dan jam servis perlu dibatasi hak akses |
| U33 | Tombol perintah diberi garis warna di kiri, bukan lampu bulat seperti gambar konsep [A] | Lampu bulat merah di tombol Stop mirip E-stop, padahal K22 melarangnya |

## 11. Hasil verifikasi

| Hal | Hasil |
| --- | --- |
| Tampilan EMF di KTP900 Basic | Tampil benar di simulator. Di panel nyata belum diverifikasi |
| `AcknowledgeAlarm` di KTP900 Basic | Tidak tersedia. `AlarmViewAcknowledgeAlarm` tersedia dan bekerja |
| Batas 100 objek | Tidak terlampaui (86). Compile 0 error, 0 warning |
| Tren setelah pindah layar | Tetap terisi di simulator |

## 12. Rujukan

Dokumentasi resmi WinCC V20, dibuka 25 Desember 2026.

| Kode | Halaman |
| --- | --- |
| M5 | [Basic Panel 2nd Generation](https://docs.tia.siemens.cloud/r/en-us/v20/performance-features-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/performance-features-of-the-devices-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/basic-panel-2nd-generation-basic-panels) |
| M6 | [Objects for Basic Panels](https://docs.tia.siemens.cloud/r/en-us/v20/creating-screens-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/display-and-operating-elements-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/device-dependency-of-the-objects-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/objects-for-basic-panels-basic-panels) |
| M7 | [Storing an external image in the graphics library](https://docs.tia.siemens.cloud/r/en-us/v20/using-global-functions-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/managing-languages-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/using-language-specific-graphics-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/storing-an-external-image-in-the-graphics-library-basic-panels-panels-comfort-panels-rt-advanced-rt-professional) |
| M8 | [System functions for Basic Panels](https://docs.tia.siemens.cloud/r/en-us/v20/working-with-system-functions-and-runtime-scripting-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/reference-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/function-list-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/device-dependency-basic-panels-panels-comfort-panels-rt-advanced-rt-professional/system-functions-for-basic-panels-basic-panels) |
