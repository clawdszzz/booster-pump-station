# 07 · Panduan ladder

Panduan menggambar blok LAD, network demi network. Acuan perilaku: [FDS](01_FDS.md).

| Tahap | Blok | Status |
| --- | --- | --- |
| 3 | `FB_AnalogIn` | Digambar di TIA pada 25 Desember 2026, termasuk OB1 network 1-3. *Software (rebuild all)*: 0 error, 0 warning. Sudah diekspor dan isinya cocok dengan panduan. Uji blok A1-A7: **LULUS** di PLCSIM (bagian 6A) |
| 3 | `FB_PumpVFD` | Digambar di TIA pada 25 Desember 2026: 25 network dan OB1 network 4-6. *Software (rebuild all)*: 0 error, 0 warning ([bukti](img/tahap3/pump_compile.jpg)). Sudah diekspor pada 25 Desember 2026 dan isinya cocok dengan panduan. OB1 (`Main`) diekspor ulang pada hari yang sama: 6 network, semua pin cocok dengan bagian 5. Uji blok P1-P11: **LULUS** di PLCSIM (bagian 6B) |
| 4 | `FB_Alarms`, `FB_DutyStandby`, `FB_Station`, OB1, OB100 | Digambar di TIA pada 25 Desember 2026: 22, 14, dan 22 network, OB1 5 network, OB100 2 network. Compile: 0 error, 0 warning. Sudah diekspor dan semua pin cocok dengan panduan. 26 uji Tahap 4: **COCOK** di PLCSIM (bagian 13). Disetujui Samuel pada 25 Desember 2026 |
| 5 | `FB_PressureCtrl`, OB30 | Digambar di TIA pada 25 Desember 2026: 7 dan 2 network. Compile: 0 error, 0 warning ([bukti](img/tahap5/compile.jpg)). Sudah diekspor dan semua pin cocok dengan panduan. 12 uji C1-C12: **COCOK** di PLCSIM. PID sudah di-tuning (bagian 17). Disetujui Samuel |
| 6 | `FC_HmiCmd`, perubahan OB1, `FB_Alarms`, `FB_DutyStandby`, `FB_Station` | Digambar di TIA pada 28 Desember 2026. Compile: 0 error, 0 warning. Diuji ulang di PLCSIM (bagian 18). Sudah diekspor pada hari yang sama dan isinya cocok dengan bagian 18 |

Rancangan kedua blok Tahap 3 sudah dicoba di PC terhadap `FB_PlantModel` dengan `python sim/test_tahap3.py`, dan 39 dari 39 pemeriksaan cocok [S]. Itu membuktikan rancangannya, bukan ladder di TIA.

**Urutan kerja:** bagian 2 (data) → 3 (`FB_AnalogIn`) → 5 (OB1, network 1-3) → ekspor dan review → uji 6A. Setelah itu baru `FB_PumpVFD` dengan urutan yang sama. Kesalahan lebih mudah dicari jika blok diuji satu per satu.

## 1. Keputusan rancangan

Untuk Tahap 3. Disetujui Samuel pada 25 Desember 2026 dan sudah dimasukkan ke FDS bagian 14 dan 19. Keputusan Tahap 4 ada di bagian 7.

| ID | Keputusan | Alasan |
| --- | --- | --- |
| U9 | Delay alarm proses (A12-A17) dihitung di `FB_Alarms`. `FB_AnalogIn` hanya memberi status batas dan delay 1 s untuk `Bad` | A14 dan A15 baru boleh dihitung setelah syarat aktifnya terpenuhi. Syarat itu tidak diketahui `FB_AnalogIn` |
| U10 | Fault pompa di-latch di `FB_PumpVFD`. `FB_Alarms` menampilkannya tanpa latch kedua | Dua latch untuk satu fault bisa berbeda status |
| U11 | Fault VFD juga dihapus selama pulsa acknowledge, bukan hanya pada saat Reset ditekan | VFD baru menghapus fault-nya sesaat setelah pulsa. Tanpa ini, operator harus menekan Reset dua kali |
| U12 | `Available` memakai `FltComm` (setelah 1 s), bukan `VfdCommOk` langsung | Gangguan komunikasi sesaat tidak memicu takeover tanpa alarm |
| U13 | Mode selain 1 dan 2 dianggap Out of Service | Nilai mode yang salah tidak boleh menjalankan pompa |
| U14 | Parameter baru: `BadTime` 1 s, `PressLLReset` 2,1 bar, dan rentang `PressRange`, `LevelRange`, `FlowRange` | Nilainya sudah ada di FDS, tetapi belum punya tag |
| U15 | Nilai awal `ManSpeedA/B` = 88% [A] dan `ModeA/B` = 1 [A] | 88% adalah kecepatan kerja sekitar 4 bar. Mode Auto sesuai kondisi awal FAT |

## 2. Data

UDT dan DB sudah ditulis di [03_Data_Pompa_Analog.scl](../plc/scl/03_Data_Pompa_Analog.scl). Isinya hanya data, tanpa logika. Di-import dan di-compile di TIA pada 25 Desember 2026: 0 error, 0 warning.

- [x] 1. *External source files* → *Add new external file* → pilih `03_Data_Pompa_Analog.scl`.
- [x] 2. Klik kanan → *Generate blocks from source*. Hasilnya: `UDT_AnalogIn`, `UDT_PumpVFD`, `DB_Param`, `DB_Pumps`, `DB_Station`, `DB_Hmi`.
- [x] 3. Buka `DB_Hmi`. Kolom *Retain* harus tercentang untuk `ModeA` dan `ModeB` saja. Jika TIA menolak baris `VAR RETAIN`, hapus kata `RETAIN` di sumbernya, generate lagi, lalu centang manual. Kabari saya supaya file di repo ikut diperbaiki.
- [x] 4. Compile *Software (only changes)*. Target: 0 error.

## 3. `FB_AnalogIn`

**Tugas:** mengubah nilai mentah menjadi satuan teknik, mendeteksi sinyal rusak, dan memberi status batas dengan hysteresis. Satu blok, tiga instance.

*Add new block* → *Function block*, bahasa **LAD**.

### Interface

| Bagian | Nama | Tipe | Nilai awal | Isi |
| --- | --- | --- | --- | --- |
| Input | `Raw` | Int | 0 | Nilai mentah |
| Input | `Range` | Real | 10.0 | Nilai pada 20 mA |
| Input | `LimHH`, `LimH` | Real | 1000000.0 | Batas atas |
| Input | `LimL`, `LimLL` | Real | -1000000.0 | Batas bawah |
| Input | `LimLLReset` | Real | -1000000.0 | LL hilang di atas nilai ini |
| Input | `Hyst` | Real | 0.0 | Hysteresis HH, H, dan L |
| InOut | `Sig` | `"UDT_AnalogIn"` | - | Hasil |
| Static | `InRange` | Bool | FALSE | Nilai mentah di dalam rentang |
| Static | `tonBad` | TON_TIME | - | Dibuat otomatis saat timer ditaruh sebagai *Multi instance* |
| Temp | `tempNorm`, `tempScaled` | Real | - | Hasil antara |
| Temp | `tempHHReset`, `tempHReset`, `tempLReset` | Real | - | Titik hilang |
| Constant | `RawFull` | Int | 27648 | Nilai mentah pada 20 mA |

Nilai awal 1000000 membuat batas yang pinnya dikosongkan tidak pernah aktif. Jadi LT-101 tidak perlu HH dan H, dan FT-101 tidak perlu batas sama sekali.

### Network

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 1 | Nilai mentah di dalam rentang | Kotak `IN_RANGE` (MIN `DB_Param.RawMin`, VAL `Raw`, MAX `DB_Param.RawMax`) → coil `InRange` | Dipakai network 2 dan 3. Dihitung sekali supaya keduanya selalu sepakat |
| 2 | Sinyal rusak | `InRange` (NC) → `TON`, PT `DB_Param.BadTime` → coil `Sig.Bad` | Delay 1 s menyaring gangguan sesaat |
| 3 | Scaling dan tahan nilai valid | `InRange` (NO) → EN `NORM_X` (0 - `RawFull`) → `SCALE_X` (0.0 - `Range`) → `LIMIT` (0.0 - `Range`) → `Sig.Value` | Selama sinyal di luar rentang, rantai ini tidak dieksekusi, jadi nilai lama tertahan (U5). `LIMIT` memotong nilai di bawah 4 mA dan di atas 20 mA |
| 4 | Titik hilang | `SUB`: `LimHH` - `Hyst` → `tempHHReset`. `SUB`: `LimH` - `Hyst` → `tempHReset`. `ADD`: `LimL` + `Hyst` → `tempLReset` | Harus sebelum network 5-7, karena Temp kosong di awal setiap siklus |
| 5 | Batas HH | Kotak `SR` pada `Sig.HH`. S: `Sig.Value` >= `LimHH`. R1: `Sig.Value` < `tempHHReset` | Hysteresis mencegah status berkedip di sekitar batas |
| 6 | Batas H | Sama, untuk `Sig.H`, `LimH`, `tempHReset` | |
| 7 | Batas L | `SR` pada `Sig.L`. S: `Sig.Value` <= `LimL`. R1: `Sig.Value` > `tempLReset` | Arahnya terbalik dari batas atas |
| 8 | Batas LL | `SR` pada `Sig.LL`. S: `Sig.Value` <= `LimLL`. R1: `Sig.Value` > `LimLLReset` | Level butuh jarak besar (0,3 dan 0,6 m), jadi titik hilangnya punya pin sendiri |

**Yang sering salah**

- `NORM_X`: VALUE, MIN, dan MAX bertipe Int, OUT bertipe Real. Isi pilihan tipe di atas kotak, jangan dibiarkan `???`.
- `SR` dan `RS` adalah dua kotak berbeda. Yang dipakai selalu **`SR`**, dengan input `S` dan `R1`. Pada kotak ini `R1` menang jika keduanya 1 [M6]. Klik kotaknya, tekan F1, dan pastikan sendiri: tabel uji di bagian 6 **tidak** bisa menangkap kotak yang tertukar, karena S dan R1 hampir tidak pernah 1 bersamaan.
- Semua cabang network 3 harus berada di belakang kontak `InRange`. Jika `LIMIT` terhubung langsung ke power rail, nilai tidak tertahan.

**Batasan:** jika CPU dinyalakan saat kabel LT-101 sudah putus, belum ada nilai valid untuk ditahan. `Value` = 0, sehingga L dan LL ikut aktif bersama `Bad`. Pompa tetap berhenti, jadi arahnya aman.

## 4. `FB_PumpVFD`

**Tugas:** mode, interlock, supervisi, perintah telegram 1, dan jam operasi untuk satu pompa. Satu blok, dua instance.

### Interface

| Bagian | Nama | Tipe | Isi |
| --- | --- | --- | --- |
| Input | `Mode` | Int | 1 Auto, 2 Manual, 3 Out of Service |
| Input | `AutoRun` | Bool | Perintah jalan dari stasiun |
| Input | `AutoSpeed` | Real | Kecepatan Auto (%) |
| Input | `ManSpeed` | Real | Kecepatan Manual (%) |
| Input | `Interlock` | Bool | 1 = pompa harus berhenti |
| Input | `LocalStop` | Bool | NC, 1 = tidak ditekan |
| Input | `Reset` | Bool | Pulsa reset fault |
| Input | `BreakerOk`, `VfdCommOk` | Bool | 1 = sehat |
| Input | `ZSW1` | Word | Status word |
| Input | `NIST` | Int | Kecepatan aktual, 16384 = 100% |
| Output | `STW1` | Word | Control word |
| Output | `NSOLL` | Int | Setpoint, 16384 = 100% |
| InOut | `ManStart`, `ManStop`, `ServiceReset` | Bool | Pulsa dari HMI, dihapus blok ini |
| InOut | `Pump` | `"UDT_PumpVFD"` | Status pompa |
| Static | `InService`, `VfdFault`, `AckActive`, `ManRun`, `SecTick` | Bool | |
| Static | `RunSecTotal`, `RunSecService` | DInt | **Retain** |
| Static | `tpAck` | TP_TIME | Multi instance |
| Static | `tonComm`, `tonStart`, `tonDev`, `tonSec` | TON_TIME | Multi instance |
| Temp | `tempNorm`, `tempDev`, `tempMan`, `tempRaw`, `tempLim`, `tempNsoll` | Real | |
| Temp | `tempStw` | Word | |

| Constant | Tipe | Nilai |
| --- | --- | --- |
| `StwStop` | Word | `16#047E` |
| `StwRun` | Word | `16#047F` |
| `StwAck` | Word | `16#04FE` |
| `SpeedFull` | Int | 16384 |
| `SpeedScale` | Real | 163.84 |
| `TickTime` | Time | `T#1s` |
| `SecPerHour` | DInt | 3600 |

**Retain** diatur di kolom *Retain* pada FB, bukan di instance DB. Pengaturan ini berlaku untuk semua instance [M5, hal. 18]. Karena itu penghitung detik ada di FB, bukan di `UDT_PumpVFD`: state dan fault di UDT tidak boleh ikut retain (K15).

### Network

Urutannya penting. Fault harus dihitung sebelum `RunCmd`, dan `RunCmd` sebelum `STW1`, supaya pompa berhenti pada siklus yang sama.

**Mode dan status VFD**

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 1 | Mode Auto | `Mode` == 1 → coil `Pump.ModeAuto` | |
| 2 | Mode Manual | `Mode` == 2 → coil `Pump.ModeManual` | |
| 3 | Pompa dalam layanan | `Pump.ModeAuto` paralel `Pump.ModeManual` → coil `InService` | Nilai mode lain otomatis Out of Service (U13) |
| 4 | Status word | Tiga rung: `ZSW1.%X2` → `Pump.Running`. `ZSW1.%X3` → `VfdFault`. `ZSW1.%X6` → `Pump.Inhibited` | Bit dibaca sekali di sini. Network lain memakai nama, bukan nomor bit |
| 5 | Kecepatan aktual | `NORM_X` (Int, 0 - `SpeedFull`) → `SCALE_X` (0.0 - 100.0) → `Pump.SpeedAct` | |

**Fault**

Semua fault memakai pola yang sama: kotak `SR`, S = penyebab, R1 = `Reset` **dan** penyebab sudah hilang.

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 6 | Pulsa acknowledge VFD | `Reset` dan `VfdFault` → `TP`, PT `DB_Param.AckPulse` → coil `AckActive` | Syarat `VfdFault` wajib. `16#04FE` punya bit 0 = 0, jadi tanpa syarat ini Reset akan menghentikan pompa yang sehat |
| 7 | Fault VFD (A02/A03) | S: `InService` dan `VfdFault`. R1: `VfdFault` (NC), lalu `Reset` paralel `AckActive`. → `Pump.FltVfd` | Lihat U11 |
| 8 | Breaker terbuka (A20/A21) | S: `InService` dan `BreakerOk` (NC). R1: `Reset` dan `BreakerOk` (NO). → `Pump.FltBreaker` | Tanpa delay |
| 9 | Komunikasi putus (A22/A23) | `InService`, `BreakerOk` (NO), `VfdCommOk` (NC) → `TON`, PT `DB_Param.CommTimeout` → S. R1: `Reset` dan `VfdCommOk` (NO). → `Pump.FltComm` | Ditahan saat breaker terbuka, karena VFD tanpa daya pasti putus komunikasi |
| 10 | Gagal start (A04/A05) | `Pump.RunCmd` dan `Pump.Running` (NC) → `TON`, PT `DB_Param.StartTimeout` → S. R1: `Reset` dan `tonStart.Q` (NC). → `Pump.FltStart` | `RunCmd` berasal dari siklus sebelumnya. Itu tidak masalah untuk timer 3 s |
| 11 | Selisih kecepatan | `SUB`: `Pump.SpeedRef` - `Pump.SpeedAct` → `ABS` → `tempDev` | Selisih bisa positif atau negatif |
| 12 | Deviasi kecepatan (A06/A07) | `Pump.RunCmd`, `Pump.Running`, `tempDev` > `DB_Param.SpeedDevMax` → `TON`, PT `DB_Param.SpeedDevTime` → S. R1: `Reset` dan `tonDev.Q` (NC). → `Pump.FltDev` | 8 s lebih lama dari ramp 5 s |
| 13 | Gabungan fault | Lima fault paralel → coil `Pump.Fault` | |

**Perintah jalan**

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 14 | Pompa tersedia | `Interlock` (NC), `Pump.Fault` (NC), `Pump.ModeAuto` → coil `Pump.Available` | Dibaca stasiun untuk memilih duty |
| 15 | Perintah jalan manual | `SR` pada `ManRun`. S: `ManStart`. R1, semuanya paralel: `Interlock`, `LocalStop` (NC), `Pump.Fault`, `Pump.ModeManual` (NC), `ManStop` | Reset dominan: start selalu kalah dari stop dan interlock. Setelah interlock hilang, operator harus menekan start lagi |
| 16 | Perintah jalan | `Interlock` (NC), `Pump.Fault` (NC), lalu cabang (`Pump.ModeAuto` dan `AutoRun`) paralel `ManRun` → coil `Pump.RunCmd` | Interlock ada di sisi kiri dan berlaku untuk kedua mode. Tidak ada jalur yang melewatinya |

**Output ke VFD**

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 17 | Pilih sumber kecepatan | `LIMIT` (`ManSpeedMin`, `ManSpeed`, `ManSpeedMax`) → `tempMan`. `SEL`: G `Pump.ModeManual`, IN0 `AutoSpeed`, IN1 `tempMan` → `tempRaw` | Batas 50-100% hanya untuk Manual. Batas Auto ada di PID |
| 18 | Setpoint kecepatan | `LIMIT` (0.0, `tempRaw`, 100.0) → `tempLim`. `SEL`: G `Pump.RunCmd`, IN0 0.0, IN1 `tempLim` → `Pump.SpeedRef` | Setpoint 0 saat berhenti |
| 19 | NSOLL | `MUL`: `Pump.SpeedRef` x `SpeedScale` → `tempNsoll` → `ROUND` (Real ke Int) → `NSOLL` | 88% menjadi 14418 |
| 20 | STW1 | `SEL`: G `Pump.RunCmd`, IN0 `StwStop`, IN1 `StwRun` → `tempStw`. `SEL`: G `AckActive`, IN0 `tempStw`, IN1 `StwAck` → `STW1` | Satu tempat penulisan, dan urutan prioritasnya terlihat: acknowledge, jalan, berhenti |

**Jam operasi dan perintah HMI**

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 21 | Detak 1 detik | `Pump.Running` dan `SecTick` (NC) → `TON`, PT `TickTime` → coil `SecTick` | Timer me-reset dirinya sendiri, jadi `SecTick` = 1 selama satu siklus |
| 22 | Hitung detik jalan | `SecTick` → EN `ADD`: `RunSecTotal` + 1. `ADD`: `RunSecService` + 1 | `DInt` menghitung tepat, sedangkan `Real` kehilangan ketelitian |
| 23 | Reset jam servis | `ServiceReset` → `MOVE` 0 → `RunSecService` | Jam total tidak disentuh. Ditulis setelah penjumlahan supaya reset menang |
| 24 | Jam untuk HMI | `DIV`: `RunSecTotal` / `SecPerHour` → `Pump.HoursTotal`. Sama untuk `RunSecService` → `Pump.HoursService` | Pembagian DInt membuang sisa |
| 25 | Hapus perintah HMI | Tiga rung: `ManStart` → coil `R` `ManStart`. Sama untuk `ManStop` dan `ServiceReset` | Harus network terakhir, setelah semua perintah dibaca |

**Yang sering salah**

- Input NC di lapangan (`LocalStop`) bernilai 1 saat sehat. Pada network 15 dipakai kontak NC, supaya tombol yang ditekan atau kabel yang putus me-reset `ManRun`.
- Jangan menulis `Pump.RunCmd` di tempat lain. Semua syarat jalan harus terlihat di network 16.
- Jika `SEL` menolak tipe Real atau Word, pilih tipenya di bagian atas kotak. Pada 25 Desember 2026, `SEL` di TIA V20 menerima Real (network 17 dan 18) dan Word (network 20) dan compile tanpa error.

**Batasan**

- Satu siklus hilang setiap detik, jadi jam operasi sedikit kurang: sekitar 0,1% pada siklus 1 ms dan 0,7% pada 7 ms. Cukup untuk jadwal servis.
- Di Auto, pompa jalan lagi setelah Reset atau setelah interlock hilang jika `AutoRun` masih 1. Pada Tahap 4, `FB_Station` harus mematikan `AutoRun` pada kedua keadaan itu, karena stasiun tidak boleh start sendiri (FDS bagian 5).
- Pada VFD nyata, elektronik butuh waktu untuk menyala setelah breaker ditutup. A22 bisa muncul jika waktunya lebih dari 1 s. Di simulasi ini tidak terjadi, jadi `CommTimeout` perlu dicek saat commissioning.

## 5. Panggilan di OB1

| Network | Judul | Isi |
| --- | --- | --- |
| 1 | PT-101 tekanan header | `FB_AnalogIn`, instance `DB_AI_PT101` |
| 2 | LT-101 level tangki | `FB_AnalogIn`, instance `DB_AI_LT101` |
| 3 | FT-101 flow ke pemakai | `FB_AnalogIn`, instance `DB_AI_FT101` |
| 4 | P-101A (sementara, Tahap 3) | `FB_PumpVFD`, instance `DB_Test_PumpA` |
| 5 | P-101B (sementara, Tahap 3) | `FB_PumpVFD`, instance `DB_Test_PumpB` |
| 6 | Hapus reset (sementara, Tahap 3) | `DB_Hmi.CmdReset` → coil `R` `DB_Hmi.CmdReset` |

Network 4-6 sudah dihapus di Tahap 4, karena `FB_Station` akan memanggil kedua pompa sebagai multi instance.

| Pin `FB_AnalogIn` | PT-101 | LT-101 | FT-101 |
| --- | --- | --- | --- |
| `Raw` (`DB_IO`) | `PT101_Raw` | `LT101_Raw` | `FT101_Raw` |
| `Range` (`DB_Param`) | `PressRange` | `LevelRange` | `FlowRange` |
| `LimHH` / `LimH` | `PressHH` / `PressH` | kosong | kosong |
| `LimL` / `LimLL` | `PressL` / `PressLL` | `LevelL` / `LevelLL` | kosong |
| `LimLLReset` | `PressLLReset` | `LevelReset` | kosong |
| `Hyst` | `PressHyst` | `LevelHyst` | kosong |
| `Sig` (`DB_Station`) | `PT101` | `LT101` | `FT101` |

| Pin `FB_PumpVFD` | Pompa A | Pompa B |
| --- | --- | --- |
| `Mode`, `ManSpeed`, `ManStart`, `ManStop`, `ServiceReset` | `DB_Hmi.…A` | `DB_Hmi.…B` |
| `AutoRun` | `DB_Station.AutoRunA` | `DB_Station.AutoRunB` |
| `AutoSpeed`, `Interlock` | `DB_Station.AutoSpeed`, `.Interlock` | sama |
| `Reset`, `LocalStop` | `DB_Hmi.CmdReset`, `DB_IO.LocalStop` | sama |
| `BreakerOk`, `VfdCommOk`, `ZSW1`, `NIST`, `STW1`, `NSOLL` | `DB_IO.…A` | `DB_IO.…B` |
| `Pump` | `DB_Pumps.A` | `DB_Pumps.B` |

Salah pasang A dan B adalah kesalahan yang paling mudah terjadi di sini. Uji P11 dibuat untuk menemukannya.

## 6. Ekspor, review, dan uji

Setelah satu blok selesai dan compile 0 error, simpan project lalu ekspor. TIA akan meminta izin Openness, setujui sendiri di TIA.

```powershell
& ".\plc\tools\Export-Lad.ps1" -ProjectName BoosterPump -Block FB_AnalogIn
```

```powershell
& ".\plc\tools\Export-Lad.ps1" -ProjectName BoosterPump -Block FB_PumpVFD
```

Kabari saya setelah ekspor. Saya bandingkan isinya dengan panduan ini sebelum diuji.

**Aturan watch table:** centang ⚡ hanya pada baris yang sedang dikirim. *Modify now* mengirim **semua** baris yang dicentang, jadi `ManStartA` = 1 yang tertinggal akan ikut terkirim lagi. Sejak Tahap 3, `STW1` dan `NSOLL` ditulis program, jadi jangan diisi lewat `WT_Plant`.

Uji ini adalah uji blok, bukan FAT. Kolom *Diharapkan* berasal dari simulasi [S]. Toleransi angka ± 1%, waktu ± 0,5 s.

### 6A. `FB_AnalogIn`

Watch table `WT_Analog`: `DB_Station.PT101`, `LT101`, `FT101`, `DB_Param.RawMax`, `PressH`, `PressHH`, `DB_Sim.ForceLevel`, `BreakLT101`, dan `DB_Sim.ActPress`.

| No | Yang diubah | Yang diharapkan | Hasil | Status |
| --- | --- | --- | --- | --- |
| A1 | Tidak ada, setelah download, pompa mati | `LT101.Value` = 2,0, L = LL = 0. `PT101.Value` = 0, L = LL = 1. Semua `Bad` = 0 | `LT101.Value` = 2,0, L = LL = 0. `PT101.Value` = 0, L = LL = 1. Semua `Bad` = 0 | LULUS |
| A2 | `ForceLevel` = 0,82 → 0,79 → 0,83 → 0,86 | `LT101.L` = 0 → 1 → 1 → 0 | `Value` = 0,820 / 0,790 / 0,830 / 0,860. `L` = 0 → 1 → 1 → 0 | LULUS |
| A3 | `ForceLevel` = 0,29 → 0,50 → 0,59 → 0,61 → 2,0 | `LT101.LL` = 1 → 1 → 1 → 0 → 0 | `Value` = 0,290 / 0,500 / 0,590 / 0,610 / 2,0. `LL` = 1 → 1 → 1 → 0 → 0 | LULUS |
| A4 | `BreakLT101` = 1, lalu 0 | `Bad` = 1 setelah 1 s. `Value` tetap 2,0, L = LL = 0. Setelah pulih, `Bad` = 0 | `Bad` masih 0 saat timer 654 ms, dan 1 setelah timer penuh 1 s. Nilai mentah -32768, `Value` tetap 2,0, L = LL = 0. Setelah pulih, `Bad` = 0 | LULUS |
| A5 | `RawMax` = 10000, lalu 32511 | `LT101.Bad` = 1 setelah 1 s, `PT101.Bad` tetap 0. Lalu pulih | `LT101.Bad` masih 0 saat timer 492 ms, dan 1 setelah timer penuh 1 s. `PT101.Bad` tetap 0. Pulih setelah `RawMax` = 32511 | LULUS |
| A6 | Jalankan A 88% selama 2,5 menit (lihat catatan) | `PT101.Value` = 4,32, `FT101.Value` = 10,39. `PT101` L = LL = 0 | `PT101.Value` = 4,322, `FT101.Value` = 10,395. `PT101` L = LL = 0 | LULUS |
| A7 | Lanjut dari A6: `PressH` = 4,3 → 4,4 → 4,5 → 5,0. Ulangi dengan `PressHH`, akhiri di 5,5 | `PT101.H` = 1 → 1 → 0 → 0. Sama untuk `HH` | `H` = 1 → 1 → 0 → 0. `HH` = 1 → 1 → 0 → 0 | LULUS |

Dijalankan di PLCSIM pada 25 Desember 2026. Hasil dibaca langsung dari `WT_Analog`. Bukti layar: [A4](img/tahap3/analog_A4_sinyal_putus.jpg) dan [A6](img/tahap3/analog_A6_pompa_88persen.jpg).

- **Sebelum A1**, CPU di-STOP lalu di-RUN, karena pompa B masih jalan dari uji Tahap 2.
- **Belum dicakup uji ini:** sinyal putus pada PT-101 dan FT-101, dan hysteresis L/LL pada PT-101. Logikanya satu blok yang sama. Sinyal putus diuji lagi di FAT T14 dan T19.
- **A5** menguji batas atas dengan menurunkan batasnya, karena model tidak bisa menghasilkan nilai mentah di atas 32511.
- **A6 dan A7** butuh pompa jalan. Sebelum `FB_PumpVFD` ada, isi `NSOLL_A` = 14418 dan `STW1_A` = `16#047E`, lalu `16#047F` lewat `WT_Plant`, seperti uji Tahap 2.
- **A7** mengubah batas, bukan tekanan. Pada 4,32 bar, batas 4,4 baru hilang di bawah 4,3 bar, jadi status harus bertahan.

### 6B. `FB_PumpVFD`

Watch table `WT_PumpA`: semua isi `DB_Pumps.A`, `DB_IO.STW1_A`, `NSOLL_A`, `ZSW1_A` (Hex untuk word), `DB_Station.AutoRunA`, `AutoSpeed`, `Interlock`, tag `DB_Hmi` untuk A, `CmdReset`, tag `DB_Sim` untuk A, `LocalStop`, dan `RunSecTotal`, `RunSecService`. Sejak Tahap 4 kedua jam itu ada di `DB_StationLogic.PumpA`.

"Reset" berarti `CmdReset` = 1. PLC menghapusnya sendiri. Sebelum Reset, kembalikan dulu `AutoRunA` = 0.

| No | Yang diubah | Yang diharapkan | Hasil | Status |
| --- | --- | --- | --- | --- |
| P1 | Tidak ada, setelah download | `STW1_A` = `16#047E`, `NSOLL_A` = 0, `Available` = 1, `Fault` = 0 | `STW1_A` = `16#047E`, `NSOLL_A` = 0, `Available` = 1, `Fault` = 0 | LULUS |
| P2 | `AutoRunA` = 1 | `STW1_A` = `16#047F`, `NSOLL_A` = 14418, `Running` = 1. `SpeedAct` naik ke 88 dalam 4,4 s. Tidak ada fault | `STW1_A` = `16#047F`, `NSOLL_A` = 14418, `Running` = 1. `SpeedAct` 20 → 44 → 66, laju 19,8%/s atau 4,4 s sampai 88. Akhirnya 88,0, tanpa fault | LULUS |
| P2b | `Interlock` = 1, lalu 0 | `RunCmd` = 0, `STW1_A` = `16#047E`, `Available` = 0, `Fault` = 0. Setelah 0, A jalan lagi karena `AutoRunA` masih 1 | `RunCmd` = 0, `STW1_A` = `16#047E`, `Available` = 0, `Fault` = 0. Setelah 0, A jalan lagi sampai 88,0 | LULUS |
| P3a | `FaultVfdA` = 1, lalu Reset | `FltVfd` = 1, `STW1_A` = `16#047E`, `NSOLL_A` = 0, `Available` = 0. Reset ditolak | `FltVfd` = 1, `STW1_A` = `16#047E`, `NSOLL_A` = 0, `Available` = 0. Setelah Reset, `FltVfd` tetap 1 | LULUS |
| P3b | `AutoRunA` = 0, `FaultVfdA` = 0, lalu Reset | Fault bertahan sampai Reset. `STW1_A` = `16#04FE` sekitar 0,5 s, lalu `Available` = 1 | Fault bertahan sampai Reset. `16#04FE` terlihat di tiga foto berurutan, lalu kembali `16#047E`. `Fault` = 0 dan `Available` = 1 setelah satu kali Reset | LULUS |
| P4 | `NoStartA` = 1, `AutoRunA` = 1 | Setelah 3 s hanya `FltStart` = 1 | Belum fault saat timer 2,980 s, dan fault pada foto berikutnya. Hanya `FltStart` = 1 | LULUS |
| P5 | Pulihkan P4. `AutoRunA` = 1, tunggu 10 s, `StuckSpeedA` = 1. `AutoSpeed` = 80, tunggu 12 s, lalu 75 | Pada 80: tidak fault (selisih 8%). Pada 75: `FltDev` = 1 setelah 8 s | Pada 80: tidak fault selama 13 s, timer tetap 0. Pada 75: belum fault saat timer 7,897 s, dan `FltDev` = 1 pada foto berikutnya | LULUS |
| P6 | Pulihkan P5, `AutoSpeed` = 88. Jalan, lalu `BreakerOkA` di `DB_Sim` = 0 | Hanya `FltBreaker` = 1. Reset ditolak selama breaker terbuka | Hanya `FltBreaker` = 1. Setelah Reset dengan breaker terbuka, `FltBreaker` tetap 1 | LULUS |
| P7 | Pulihkan P6. Jalan, lalu `VfdCommOkA` di `DB_Sim` = 0 | Setelah 1 s `FltComm` = 1, bukan `FltStart` | Belum fault saat timer 0,925 s. `FltComm` = 1 saat timer 1 s. `FltStart` tetap 0 | LULUS |
| P8a | Pulihkan P7. Jalan di Auto, lalu `ModeA` = 2 | `RunCmd` = 0, `Available` = 0, `Fault` = 0 | `RunCmd` = 0, `Available` = 0, `Fault` = 0 | LULUS |
| P8b | `AutoRunA` = 0, `ManSpeedA` = 30, `ManStartA` = 1 | Jalan dengan `SpeedRef` = 50, `NSOLL_A` = 8192. `ManStartA` kembali 0 | `SpeedRef` = 50,0, `NSOLL_A` = 8192, `SpeedAct` = 50,0. `ManStartA` kembali 0 | LULUS |
| P8c | `Interlock` = 1, `ManStartA` = 1, lalu `Interlock` = 0 | Berhenti, start ditolak, tidak jalan sendiri | Berhenti. Start ditolak. Setelah `Interlock` = 0, tetap berhenti selama 4 s | LULUS |
| P8d | Start manual lagi, `LocalStop` di `DB_Sim` = 0, lalu 1. Start lagi, lalu `ManStopA` = 1 | Berhenti pada kedua cara, tidak jalan sendiri | Berhenti lewat `LocalStop` dan lewat `ManStopA`. Tetap berhenti setelah `LocalStop` = 1 | LULUS |
| P9 | `ModeA` = 3, `BreakerOkA` = 0, `AutoRunA` = 1, `ManStartA` = 1. Lalu `AutoRunA` = 0, `ModeA` = 1 | Mode 3: tidak jalan, tidak ada fault. Mode 1: `FltBreaker` langsung 1 | Mode 3: `RunCmd` = 0, `Fault` = 0. Mode 1: `FltBreaker` = 1 | LULUS |
| P10a | Pulihkan P9. Jalan 60 s, lalu `ServiceResetA` = 1 | `RunSecTotal` bertambah 58-60. `RunSecService` = 0, total tidak berubah | `RunSecTotal` 223 → 282, bertambah 59 dalam 60 s. Reset saat pompa berhenti: `RunSecService` 17 → 0, total tetap 300 | LULUS |
| P10b | `ModeB` = 3, CPU STOP lalu RUN | `RunSecTotal` dan `ModeB` tetap. `AutoRunA` = 0, pompa tidak jalan sendiri | STOP saat A jalan. `RunSecTotal` = 317 sebelum dan sesudah, `RunSecService` = 17, `ModeB` = 3. `AutoRunA` = 0, `RunCmd` = 0 | LULUS |
| P11 | `ModeB` = 1. Ulangi P2 dan P3 untuk B | Sama seperti A. Semua status A tidak berubah | Hasil B sama seperti P2 dan P3, termasuk pulsa `16#04FE`. Semua status A tetap: `Available` = 1, `RunCmd` = 0, `Fault` = 0, `RunSecTotal` = 317 | LULUS |

Dijalankan di PLCSIM pada 25 Desember 2026. Hasil dibaca langsung dari `WT_PumpA` dan `WT_PumpB`. Bukti layar: [P5](img/tahap3/pump_P5_deviasi.jpg), [P7](img/tahap3/pump_P7_komunikasi.jpg), [P10b](img/tahap3/pump_P10b_retain.jpg), dan [P11](img/tahap3/pump_P11_pompa_B.jpg).

- **Waktu fault** dibaca dari `ET` timer pada foto terakhir sebelum fault. Jarak antar foto sekitar 0,1 s.
- **P3b:** pulsa terlihat, tetapi lamanya tidak diukur. Nilai 0,5 s berasal dari `AckPulse`.
- **P10b** dijalankan saat A sedang jalan. Dengan begitu `AutoRunA` memang terbukti kembali ke 0.
- **Belum dicakup uji ini:** `HoursTotal` dan `HoursService`, karena baru berubah setelah pompa jalan satu jam, dan P4-P10 untuk pompa B. Kedua pompa memakai blok yang sama.

Pulsa `16#04FE` pada P3b mudah terlewat di watch table. Jika tidak terlihat tetapi fault hilang setelah satu kali Reset, pulsa itu memang terkirim, karena model hanya menghapus fault lewat bit 7 atau saat breaker dibuka.

**Selesai jika** A1-A7 dan P1-P11 cocok, ladder sudah diekspor ke `plc/lad/`, dan review tidak menyisakan temuan.

## 7. Tahap 4: keputusan rancangan

Disetujui Samuel pada 25 Desember 2026. Sudah dimasukkan ke FDS bagian 19.

| ID | Keputusan | Alasan |
| --- | --- | --- |
| U16 | Di OB1, `FB_Alarms` dipanggil **sebelum** `FB_Station` | Interlock dan Reset berlaku pada siklus yang sama. Dengan urutan sebaliknya, satu Reset hanya menghapus alarm, dan stasiun tetap di FAULT |
| U17 | Takeover terjadi jika duty tidak tersedia **dan** standby tersedia. Jika keduanya tidak tersedia, A08 langsung membawa stasiun ke FAULT | Tidak perlu masuk TAKEOVER kalau tidak ada pompa pengganti |
| U18 | Satu tag `DutyB` (Bool, retain) menggantikan `DutyLast`. 0 = duty A, 1 = duty B | Duty sekarang dan duty terakhir selalu sama. Dua tag bisa berbeda isi |
| U19 | Status alarm memakai dua UDT berisi 16 Bool, lalu disalin ke `Word1` dan `Word2` dengan `GATHER`. Tanda "sudah dilihat" per alarm diurus HMI. `CmdAck` di PLC hanya mematikan sirine | Menggantikan `UDT_Alarm` per alarm. Rung memakai nama `A01`-`A23`, bukan nomor bit |
| U20 | Latch A08 bisa di-reset begitu stasiun tidak aktif lagi, walaupun pompa masih fault | Fault pompa punya alarm sendiri dan tetap menahan Start. Tanpa ini operator harus menekan Reset dua kali |
| U21 | Delay A12-A18 menjadi parameter di `DB_Param`. Pesan "ditolak" di HMI tampil 5 s [A] | Aturan ladder nomor 6. Lima detik cukup untuk dibaca operator |

Rancangan ini sudah dicoba di PC terhadap `FB_PlantModel` dengan `python sim/test_tahap4.py`, dan 57 dari 57 pemeriksaan cocok [S]. Itu membuktikan rancangannya, bukan ladder di TIA.

**Urutan kerja:** bagian 8 (data) → 9 (`FB_Alarms`) → 10 (`FB_DutyStandby`) → 11 (`FB_Station`) → 12 (OB1 dan OB100) → ekspor dan review → uji.

## 8. Data Tahap 4

[03_Data_Pompa_Analog.scl](../plc/scl/03_Data_Pompa_Analog.scl) ditambah dan [04_Data_Alarm.scl](../plc/scl/04_Data_Alarm.scl) dibuat baru. Keduanya hanya data, tanpa logika. Di-import dan di-compile di TIA pada 25 Desember 2026: 0 error, 0 warning.

| DB | Tambahan |
| --- | --- |
| `DB_Param` | `PressHHTime` sampai `StbyTime` (delay alarm), `MsgTime` |
| `DB_Station` | `DutyB` (retain), `State`, `Active`, `DutyAvail`, `StbyAvail`, `ChgActive`, lima `Perm…`, `StartOk`, `StartRejected`, `ChgRejected` |
| `DB_Hmi` | `CmdStart`, `CmdStop`, `CmdChangeover`, `CmdAck` |
| `DB_Alarms` | `W1` (A01-A16), `W2` (A17-A23), `Word1`, `Word2`, `Trip`, `CritFault`, `Critical`, `PressArmed` |

`FB_Alarms`, `FB_DutyStandby`, dan `FB_Station` membaca dan menulis DB ini langsung, tanpa pin. Alasan: masing-masing hanya punya satu instance, jadi pin tidak memberi manfaat pemakaian ulang.

Di tabel berikut, nama DB disingkat jika jelas: `State` berarti `DB_Station.State`, `A01` berarti `DB_Alarms.W1.A01`, dan `A17` ke atas berarti `DB_Alarms.W2.A17`.

## 9. `FB_Alarms`

**Tugas:** menghitung 23 alarm, sirine, lampu, dan ringkasan alarm kritis untuk stasiun.

### Interface

| Bagian | Nama | Tipe |
| --- | --- | --- |
| Static | `tonArm`, `tonHH`, `tonH`, `tonL`, `tonLL`, `tonLevLL`, `tonLevL`, `tonStby` | TON_TIME, multi instance |
| Static | `OldA01`, `OldA08`, `OldA09`, `OldA10`, `OldA12`, `OldA15`, `OldA16` | Bool, memori tepi untuk network 18 |
| Constant | `StRunning` | Int, 20 |

### Network

Alarm yang di-latch memakai pola yang sama dengan `FB_PumpVFD`: kotak `SR`, S = penyebab, R1 = `CmdReset` **dan** penyebab sudah hilang.

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 1 | A01 E-stop aktif | S: `DB_IO.EStopOk` (NC). R1: `CmdReset` dan `DB_IO.EStopOk` (NO). → `A01` | Kontak NC di lapangan: kabel putus juga memunculkan alarm |
| 2 | A09 sinyal PT-101 rusak | S: `PT101.Bad`. R1: `CmdReset` dan `PT101.Bad` (NC). → `A09` | Delay 1 s sudah ada di `FB_AnalogIn` |
| 3 | A10 sinyal LT-101 rusak | Sama, untuk `LT101.Bad` → `A10` | |
| 4 | A11 sinyal FT-101 rusak | `FT101.Bad` → coil `A11` | Flow hanya ditampilkan, jadi tidak di-latch |
| 5 | A12 tekanan sangat tinggi | `PT101.HH` → `TON` `tonHH`, PT `PressHHTime` → S. R1: `CmdReset` dan `PT101.HH` (NC). → `A12` | Reset baru berhasil setelah tekanan turun di bawah 5,4 bar |
| 6 | A13 tekanan tinggi | `PT101.H` → `TON` `tonH`, PT `PressHTime` → coil `A13` | |
| 7 | Syarat aktif tekanan rendah | S: `Active`, lalu cabang (`PT101.Value` >= `PressArm`) paralel (`tonArm`.Q). R1: `Active` (NC). → `PressArmed`. `tonArm`: IN `Active`, PT `PressArmTime`, di rung pertama network ini | Tanpa ini, A14 dan A15 muncul di setiap start |
| 8 | A14 tekanan rendah | `PressArmed` dan `PT101.L` → `TON` `tonL`, PT `PressLTime` → coil `A14` | |
| 9 | A15 tekanan sangat rendah | `PressArmed` dan `PT101.LL` → `TON` `tonLL`, PT `PressLLTime` → S. R1: `CmdReset` dan `tonLL.Q` (NC). → `A15` | Setelah stasiun berhenti, `PressArmed` = 0, sehingga Reset berhasil walaupun tekanan masih rendah |
| 10 | A16 level sangat rendah | `LT101.LL` dan `LT101.Bad` (NC) → `TON` `tonLevLL`, PT `LevelLLTime` → coil `A16` | Hilang sendiri di atas 0,6 m, karena `LL` sudah punya hysteresis |
| 11 | A17 level rendah | `LT101.L` dan `LT101.Bad` (NC) → `TON` `tonLevL`, PT `LevelLTime` → coil `A17` | |
| 12 | Fault P-101A | Lima rung dari `DB_Pumps.A`: `FltVfd` → `A02`, `FltStart` → `A04`, `FltDev` → `A06`, `FltBreaker` → `A20`, `FltComm` → `A22` | Sudah di-latch di `FB_PumpVFD` (U10) |
| 13 | Fault P-101B | Lima rung dari `DB_Pumps.B`: → `A03`, `A05`, `A07`, `A21`, `A23` | |
| 14 | A08 kedua pompa tidak tersedia | S: `Active`, `DB_Pumps.A.Available` (NC), `DB_Pumps.B.Available` (NC). R1: `CmdReset` dan `Active` (NC). → `A08` | Hanya dinilai saat stasiun aktif (K2). Lihat U20 |
| 15 | A18 standby tidak tersedia | `State` == `StRunning` dan `StbyAvail` (NC) → `TON` `tonStby`, PT `StbyTime` → coil `A18` | |
| 16 | A19 batas servis | (`A.HoursService` >= `ServiceHours`) paralel (`B.HoursService` >= `ServiceHours`) → coil `A19` | |
| 17 | Ringkasan alarm kritis | Tiga rung: `A01`, `A09`, `A10`, `A12`, `A15` paralel → `Trip`. `Trip` paralel `A08` → `CritFault`. `CritFault` paralel `A16` → `Critical` | `Trip` menghentikan semua pompa. `CritFault` membawa stasiun ke FAULT. `Critical` menahan Start |
| 18 | Sirine | S: tujuh kontak tepi naik `-|P|-` paralel untuk `A01`, `A08`, `A09`, `A10`, `A12`, `A15`, `A16`, masing-masing dengan `Old…` sendiri. R1: `CmdAck` paralel `CmdReset`. → `DB_IO.Horn` | Tepi naik membuat sirine menyala lagi untuk alarm **baru**, walaupun alarm lama masih ada |
| 19 | Lampu jalan | `DB_Pumps.A.Running` paralel `DB_Pumps.B.Running` → coil `DB_IO.LampRun` | |
| 20 | Lampu fault | `Critical`, `DB_Pumps.A.Fault`, `DB_Pumps.B.Fault` paralel → coil `DB_IO.LampFault` | |
| 21 | Word alarm untuk HMI | `GATHER`: `DB_Alarms.W1` → `Word1`. `GATHER`: `DB_Alarms.W2` → `Word2` | HMI Basic membaca alarm dari bit di dalam word |
| ~~22~~ | Hapus acknowledge | **Dihapus** pada 28 Desember 2026 | Diganti `FC_HmiCmd`, bagian 18 |

**Yang sering salah**

- Setiap kontak `-|P|-` harus punya memori sendiri. Jika satu `Old…` dipakai dua kali, sirine tidak menyala untuk salah satunya, dan compile tidak akan melaporkannya.
- Network 14 memakai `Available` dari siklus sebelumnya. Itu benar, karena `FB_Station` dipanggil sesudah blok ini.

## 10. `FB_DutyStandby`

**Tugas:** memilih duty, takeover, dan changeover. Dipanggil di dalam `FB_Station`.

### Interface

| Bagian | Nama | Tipe | Isi |
| --- | --- | --- | --- |
| Input | `StartAccept` | Bool | Start diterima pada siklus ini |
| Output | `DutyRunning` | Bool | Pompa duty memberi feedback jalan |
| Output | `Takeover` | Bool | Duty dipindah ke standby pada siklus ini |
| Output | `ChgAccept` | Bool | Changeover diterima pada siklus ini |
| Static | `tpReject` | TP_TIME | Multi instance |
| Temp | `tempRef`, `tempAct`, `tempDev` | Real | |
| Temp | `StbyRunning`, `ChgDone`, `Swap`, `ToA`, `ToB` | Bool | |
| Constant | `StRunning` | Int | 20 |

### Network

`A` dan `B` berarti `DB_Pumps.A` dan `DB_Pumps.B`.

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 1 | Pompa duty tersedia | (`DutyB` NC, `A.Available`) paralel (`DutyB` NO, `B.Available`) → coil `DutyAvail` | Bentuk ini dipakai lagi di network 2, 3, dan 8 |
| 2 | Pompa standby tersedia | (`DutyB` NC, `B.Available`) paralel (`DutyB` NO, `A.Available`) → coil `StbyAvail` | Kebalikan network 1 |
| 3 | Pompa duty jalan | (`DutyB` NC, `A.Running`) paralel (`DutyB` NO, `B.Running`) → coil `DutyRunning` | |
| 4 | Takeover | `Active`, `DutyAvail` (NC), `StbyAvail` → coil `Takeover` | Berlaku di STARTING, RUNNING, dan TAKEOVER. Fault standby tidak memicu apa pun (K7) |
| 5 | Changeover diterima | `State` == `StRunning`, `CmdChangeover`, `DutyAvail`, `StbyAvail` → coil `ChgAccept` | Tidak bisa bersamaan dengan takeover, karena `DutyAvail` harus 1 |
| 6 | Changeover ditolak | `CmdChangeover` dan `ChgAccept` (NC) → `TP` `tpReject`, PT `MsgTime` → coil `ChgRejected` | Pesan untuk HMI (K6) |
| 7 | Selisih kecepatan standby | `SEL`: G `DutyB`, IN0 `B.SpeedRef`, IN1 `A.SpeedRef` → `tempRef`. `SEL`: G `DutyB`, IN0 `B.SpeedAct`, IN1 `A.SpeedAct` → `tempAct`. `SUB` → `ABS` → `tempDev` | Jika duty A, standby adalah B, jadi IN0 berisi B |
| 8 | Pompa standby jalan | (`DutyB` NC, `B.Running`) paralel (`DutyB` NO, `A.Running`) → coil `StbyRunning` | |
| 9 | Changeover selesai | `ChgActive`, `DutyAvail`, `StbyAvail`, `StbyRunning`, `tempDev` <= `ChgSpeedTol` → coil `ChgDone` | Memakai kecepatan, bukan hanya feedback jalan (K8) |
| 10 | Changeover aktif | `SR` pada `ChgActive`. S: `ChgAccept`. R1, semuanya paralel: `ChgDone`, `Takeover`, `StbyAvail` (NC), `Active` (NC) | `StbyAvail` (NC) adalah kasus pompa baru gagal: pompa lama tetap duty |
| 11 | Duty harus bertukar | `Takeover` paralel `ChgDone` → coil `Swap` | |
| 12 | Duty pindah ke B | (`StartAccept`, `B.Available`, lalu cabang `DutyB` NC paralel `A.Available` NC) paralel (`Swap`, `DutyB` NC) → coil `ToB` | Rotasi pada start baru. Jika A tidak tersedia, B dipakai walaupun bukan gilirannya |
| 13 | Duty pindah ke A | (`StartAccept`, `A.Available`, lalu cabang `DutyB` NO paralel `B.Available` NC) paralel (`Swap`, `DutyB` NO) → coil `ToA` | |
| 14 | Simpan duty | `SR` pada `DutyB`. S: `ToB`. R1: `ToA` | Satu-satunya tempat `DutyB` ditulis. `ToA` dan `ToB` tidak pernah 1 bersamaan |

**Yang sering salah:** kontak `DutyB` tertukar NO dan NC. Compile tidak akan menemukannya. Cek network 1, 2, 3, 7, dan 8 satu per satu.

## 11. `FB_Station`

**Tugas:** state stasiun, permissive, dan perintah jalan. Memanggil `FB_DutyStandby` dan dua `FB_PumpVFD` sebagai multi instance.

### Interface

| Bagian | Nama | Tipe |
| --- | --- | --- |
| Static | `DutyStandby` | `"FB_DutyStandby"`, multi instance |
| Static | `PumpA`, `PumpB` | `"FB_PumpVFD"`, multi instance |
| Static | `tpReject` | TP_TIME, multi instance |
| Static | `OldLocalStart` | Bool |
| Temp | `StartReq`, `StopReq`, `StartAccept`, `DutyRunning`, `Takeover`, `ChgAccept` | Bool |
| Temp | `NextState` | Int |

| Constant (Int) | Nilai |
| --- | --- |
| `StStopped` | 0 |
| `StStarting` | 10 |
| `StRunning` | 20 |
| `StTakeover` | 30 |
| `StFault` | 90 |

### Network

**Permissive dan perintah**

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 1 | Interlock pompa | `Trip` paralel `A16` → coil `Interlock` | Berlaku untuk Auto dan Manual. A08 tidak ikut, supaya pompa Manual tidak berhenti |
| 2 | Permissive start | Lima rung: `Critical` (NC) → `PermAlarm`. `EStopOk` → `PermEStop`. `DB_IO.LocalStop` → `PermLocalStop`. `LT101.Value` > `LevelReset` → `PermLevel`. `A.Available` paralel `B.Available` → `PermPump` | Setiap syarat punya tag, supaya HMI bisa menampilkan yang kurang |
| 3 | Semua permissive terpenuhi | Lima `Perm…` seri → coil `StartOk` | |
| 4 | Permintaan start | `CmdStart` paralel (`DB_IO.LocalStart` `-|P|-`, memori `OldLocalStart`) → coil `StartReq` | Tepi naik: tombol yang tertahan tidak menjalankan stasiun lagi setelah berhenti |
| 5 | Permintaan stop | `CmdStop` paralel `DB_IO.LocalStop` (NC) → coil `StopReq` | |
| 6 | Start diterima | `State` == `StStopped`, `StartReq`, `StopReq` (NC), `StartOk` → coil `StartAccept` | Stop menang atas Start |
| 7 | Start ditolak | `StartReq`, `Active` (NC), `StartAccept` (NC) → `TP` `tpReject`, PT `MsgTime` → coil `StartRejected` | |
| 8 | Duty dan standby | Panggil `FB_DutyStandby` | Sebelum transisi, karena hasilnya dipakai network 11 dan 12 |

**Transisi.** Semua transisi menulis `NextState`. Network yang lebih bawah menimpa yang di atasnya, jadi urutannya adalah urutan prioritas di FDS bagian 5.

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 9 | Awal: tetap di state sekarang | `MOVE` `State` → `NextState` | Temp kosong di awal siklus. Tanpa network ini stasiun kembali ke 0 |
| 10 | STOPPED ke STARTING | `StartAccept` → `MOVE` `StStarting` → `NextState` | |
| 11 | Ke RUNNING | Cabang (`State` == `StStarting`) paralel (`State` == `StTakeover`), lalu `ChgActive` (NC), `DutyAvail`, `DutyRunning` → `MOVE` `StRunning` → `NextState` | Mencakup start, takeover, changeover selesai, dan changeover batal |
| 12 | Ke TAKEOVER | `Takeover` paralel `ChgAccept` → `MOVE` `StTakeover` → `NextState` | |
| 13 | FAULT ke STOPPED | `State` == `StFault`, `CmdReset`, `Critical` (NC) → `MOVE` `StStopped` → `NextState` | |
| 14 | Stop dan level sangat rendah | Cabang `StopReq` paralel `A16`, lalu `State` <> `StFault` → `MOVE` `StStopped` → `NextState` | FAULT hanya keluar lewat Reset |
| 15 | Alarm kritis | `CritFault` → `MOVE` `StFault` → `NextState` | Prioritas tertinggi, jadi paling bawah |
| 16 | Simpan state | `MOVE` `NextState` → `State` | Satu-satunya tempat `State` ditulis saat RUN |
| 17 | Stasiun aktif | `State` >= `StStarting` dan `State` <= `StTakeover` → coil `Active` | |

**Perintah ke pompa**

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 18 | Perintah jalan A | `Active`, lalu cabang `DutyB` (NC) paralel `ChgActive` → coil `AutoRunA` | Saat changeover kedua pompa jalan |
| 19 | Perintah jalan B | `Active`, lalu cabang `DutyB` (NO) paralel `ChgActive` → coil `AutoRunB` | |
| 20 | P-101A | Panggil `FB_PumpVFD`, multi instance `PumpA`. Pin sesuai kolom Pompa A di bagian 5 | |
| 21 | P-101B | Panggil `FB_PumpVFD`, multi instance `PumpB`. Pin sesuai kolom Pompa B di bagian 5 | |
| ~~22~~ | Hapus perintah HMI | **Dihapus** pada 28 Desember 2026 | Diganti `FC_HmiCmd`, bagian 18 |

**Batasan**

- Perintah jalan duty yang gagal selalu mati pada siklus berikutnya, karena duty sudah pindah atau stasiun ke FAULT. Jadi pompa tidak jalan lagi sendiri setelah Reset. Ini menjawab batasan `AutoRun` di bagian 4.
- Jika kecepatan pompa baru tertahan pada selisih 5-10%, changeover tidak selesai dan tidak ada alarm. Kedua pompa tetap jalan sampai operator menekan Stop. Batas waktu changeover belum ada di FDS.
- Pada uji Tahap 4 (bagian 13), `AutoSpeed` masih tetap 88%. Sejak Tahap 5 nilainya ditulis `FB_PressureCtrl`.

## 12. OB1 dan OB100

| Network OB1 | Judul | Isi |
| --- | --- | --- |
| 1 | Perintah HMI | `FC_HmiCmd`. Ditambah setelah FAT (bagian 18) |
| 2-4 | PT-101, LT-101, FT-101 | Tidak berubah |
| 5 | Alarm | `FB_Alarms`, instance `DB_AlarmLogic` |
| 6 | Stasiun | `FB_Station`, instance `DB_StationLogic` |

Hapus network 4-6 lama. Setelah itu hapus `DB_Test_PumpA` dan `DB_Test_PumpB`. Jam operasi dari uji Tahap 3 ikut hilang, dan itu tidak masalah.

| Network OB100 | Judul | Isi |
| --- | --- | --- |
| 1 | Stasiun mulai dari STOPPED | `MOVE` 0 → `State` |
| 2 | Perintah jalan mati | Dua coil `R`: `AutoRunA` dan `AutoRunB` |

Data ini memang tidak retain, jadi nilainya sudah 0 setelah restart. OB100 menulisnya sekali lagi supaya syarat aman ini terlihat di program dan tidak bergantung pada pengaturan retain.

**Retain pada multi instance: terbukti** pada 25 Desember 2026 lewat STOP dan RUN (T18, bagian 13). `RunSecTotal` dan `RunSecService` retain di `FB_PumpVFD`. Sifat itu tetap berlaku setelah menjadi multi instance di `FB_Station`.

## 13. Uji Tahap 4

Ujinya memakai uji FAT bertanda Tahap 4 di [06_FAT_Test_Plan.md](06_FAT_Test_Plan.md). Status di sana tetap **BELUM DIUJI** sampai dijalankan di PLC. Kecepatan tetap 88%, jadi kriteria tekanan T05 dan T10 baru dinilai di Tahap 5.

Pembanding dari simulasi [S], kecepatan tetap 88%:

| Uji | Hasil simulasi |
| --- | --- |
| T05 | State 20 → 30 → 20, tekanan terendah 3,56 bar pada `Demand` = 15 |
| T06, T29 | Alarm gagal start setelah 3,0 s |
| T10 | Duty bertukar setelah 4,2 s, selisih kecepatan 4% |
| T11, T14, T30 | Pompa berhenti 1,1 s setelah penyebab muncul |
| T13 | 2,0 bar setelah 12,6 s, A15 muncul 10,0 s kemudian |
| T21 | A17 setelah 5,1 s |

**Hasil: 26 uji cocok di PLCSIM.** Dijalankan pada 25 Desember 2026. Hasil dibaca dari watch table `WT_Stasiun` dan `WT_Setelan`. Ini uji blok, bukan FAT: status di rencana FAT tetap **BELUM DIUJI** sampai Samuel menjalankan atau menyetujuinya.

| Uji | Hasil di PLCSIM |
| --- | --- |
| T01 | State 0, kedua STW1 = `16#047E`, `Word1` dan `Word2` = 0 ([bukti](img/tahap4/T01_kondisi_awal.jpg)) |
| T05 | `Demand` = 15. A02 dan A18, B menjadi duty, state 20. Tekanan terendah yang terbaca 3,58 bar ([bukti](img/tahap4/T05_takeover.jpg)) |
| T06 | A05 muncul 2-4 s setelah Start. A04 belum ada pada sekitar 2 s dan sudah ada pada foto berikutnya, sekitar 8 s. Pompa lain jalan, state 20 ([bukti](img/tahap4/T06_gagal_start_A.jpg)) |
| T08 | A02, A03, A08, state 90, kedua STW1 = `16#047E`, sirine menyala ([bukti](img/tahap4/T08_kedua_pompa_gagal.jpg)) |
| T09 | Duty berurutan A, B, A |
| T10 | State 30 lalu 20, duty bertukar dua arah. Foto pertama setelah pertukaran: 84% dan 88%. A14 tidak muncul |
| T11 | A16, state 0. Start ditolak pada 0,5 m dan diterima pada 0,7 m |
| T13 | 2,0 bar setelah sekitar 12 s. A14, lalu A15 sekitar 10 s setelah 2,0 bar, state 90. A11 muncul sebentar ([bukti](img/tahap4/T13_pipa_bocor.jpg)) |
| T14 | A09, state 90. A12 dan A15 tidak muncul selama 14 s ([bukti](img/tahap4/T14_PT101_putus.jpg)) |
| T15 | A01, state 90. Setelah `EStopOk` = 1 pompa tidak start sendiri ([bukti](img/tahap4/T15_estop.jpg)) |
| T16 | A16, A berhenti, start manual ditolak. Setelah level 2,0 m A tetap berhenti |
| T17 | Reset pertama: A01 tetap. Reset kedua: A01 hilang, state 0 |
| T18 | Setelah STOP dan RUN: state 0, tidak ada pompa jalan ([bukti](img/tahap4/T18_cpu_restart.jpg)). `PidState` belum ada, dinilai di Tahap 5 |
| T19 | Hanya A11, state tetap 20. A11 hilang sendiri |
| T21 | A17 belum ada pada sekitar 3 s, sudah ada pada sekitar 6 s. State tetap 20, A17 hilang sendiri |
| T22 | A03 dan A18, state 20, A tidak terganggu |
| T23 | A19 muncul lalu hilang. `RunSecService` A 575 → 0, `RunSecTotal` A tetap 575 |
| T24 | A20 lalu A21, takeover. A22 dan A23 tidak muncul |
| T25 | A22 lalu A23, takeover. A04 dan A05 tidak muncul |
| T26 | Diuji saat giliran B: A tetap menjadi duty. A18 muncul, A21 tidak, changeover ditolak ([bukti](img/tahap4/T26_out_of_service.jpg)) |
| T27 | A berhenti, B mengambil alih, state 20, A18 |
| T28 | State 20, duty tetap, `ChgRejected` = 1. Pesan HMI dinilai di Tahap 6 |
| T29 | A05, A tetap duty dan jalan, state kembali 20 ([bukti](img/tahap4/T29_changeover_gagal.jpg)) |
| T30 | A10, state 90. A16 dan A17 tidak muncul |
| T32 | Sirine menyala untuk A01, mati setelah Ack, menyala lagi untuk A09. A01 tidak hilang oleh Ack |
| T34 | `LocalStart` menjalankan stasiun. `LocalStop` = 0 menghentikan A (Auto) dan B (Manual), state 0 |

- **Retain terbukti:** pada T18, `RunSecTotal` A dan B (631 dan 292), `RunSecService` A (56), serta `DutyB` tidak berubah setelah STOP dan RUN.
- **Waktu hanya perkiraan.** Watch table dibaca lewat foto layar dengan jarak 1 s atau lebih, jadi delay 1 s dan 3 s belum diukur teliti.
- **State 30 saat takeover (T05) tidak terlihat**, karena lebih singkat dari jarak foto. Pada changeover state 30 terlihat jelas.
- **Kondisi awal:** uji dijalankan berurutan. Alarm dihapus sebelum uji berikutnya, tetapi CPU tidak di-restart setiap kali dan tekanan tidak selalu stabil lebih dulu.
- **Belum dicakup:** `LampRun` dan `LampFault`, `ServiceResetB`, dan `CmdAck` untuk alarm selain A01 dan A08.

## 14. Tahap 5: keputusan rancangan

Disetujui Samuel pada 25 Desember 2026. Sudah dimasukkan ke FDS bagian 19.

| ID | Keputusan | Alasan |
| --- | --- | --- |
| U22 | `PID_Compact` memakai instance DB sendiri, `PID_Pressure`. Bukan multi instance di `FB_PressureCtrl` | Muncul di *Technology objects*, jadi layar *Configuration* dan *Commissioning* langsung bisa dibuka online. Pada multi instance, layar commissioning hanya bisa dibuka lewat instance DB [M4, hal. 52] |
| U23 | Mode PID diminta dengan membandingkan `Active` dan `PidState`, bukan dengan tepi `Active` | Jika PID berhenti sendiri saat stasiun jalan, permintaan diulang sampai berhasil. Tuning (state 1 dan 2) tidak terganggu, karena permintaan automatic hanya muncul pada state 0 |
| U24 | `AutoSpeed` = output PID yang dibatasi lagi dengan batas milik PID (70-100%). Nilai awalnya 70%, bukan 88% | Saat inactive, output PID 0,0. Pompa Auto tidak boleh menerima 0%, walaupun hanya sesaat. Batasnya dibaca dari `PID_Pressure.Config`, jadi angka 70 dan 100 hanya ada di satu tempat |
| U25 | `PressSp` ada di `DB_Hmi`, retain, nilai awal 4,0 bar. PLC menulis balik nilai yang sudah dibatasi. `PressSpDefault` dihapus dari `DB_Param` | Operator langsung melihat nilai yang benar-benar dipakai. Nilai awal cukup ditulis di DB |
| U26 | Waktu siklus PID diisi tetap 0,1 s. Pengukuran dan pengawasan otomatisnya dimatikan [A] | Siemens menyarankan ini untuk PLCSIM, karena siklus OB30 di simulasi bisa berubah-ubah [M4, hal. 104]. Pada CPU nyata, keduanya harus dinyalakan lagi |

Rancangan ini sudah dicoba di PC dengan `python sim/test_tahap5.py`, dan 101 dari 101 pemeriksaan cocok [S]. Isinya uji FAT Tahap 5, kasus tepi, dan semua uji Tahap 4 yang diulang dengan PID. Itu membuktikan rancangannya, bukan ladder di TIA.

Manual tidak menulis persis bagaimana V3.0 membatasi integral. Sebelum ladder digambar, uji dijalankan dengan tiga dugaan (118 pemeriksaan). Setelah ada rekaman PLCSIM, dugaan itu diganti dengan perilaku yang terukur: integral diisi supaya P + I tepat di dalam batas saat mulai, lalu berhenti selama output jenuh. `python sim/check_pid_model.py` memutar ulang rekaman ke model itu. Selisihnya 0,00% pada 14.142 sampel.

**Urutan kerja:** bagian 15 (data) → 16 (`FB_PressureCtrl`, konfigurasi PID, OB30) → ekspor dan review → 17 (uji dan tuning).

## 15. Data Tahap 5

[03_Data_Pompa_Analog.scl](../plc/scl/03_Data_Pompa_Analog.scl) sudah di-import ke TIA pada 25 Desember 2026.

| DB | Perubahan |
| --- | --- |
| `DB_Hmi` | Tambah `PressSp` (Real, 4.0, retain) |
| `DB_Station` | Tambah `PidState` (Int) dan `PidError` (Bool). Nilai awal `AutoSpeed` dari 88.0 menjadi 70.0 |
| `DB_Param` | `PressSpDefault` dihapus. `PressSpMin` dan `PressSpMax` tetap |

- [x] 1. Import `03_Data_Pompa_Analog.scl`, dengan cara yang sama seperti bagian 2.
- [x] 2. *Software (rebuild all)*. Target: 0 error. Semua blok ikut di-compile, karena struktur DB berubah.
- [x] 3. Saat download, pilih *Re-initialize*. Jam operasi dan mode di PLCSIM kembali ke nilai awal.

## 16. `FB_PressureCtrl`

**Tugas:** membatasi setpoint, mengatur mode PID sesuai state stasiun, dan mengirim kecepatan ke pompa. Dipanggil di OB30.

*Add new block* → *Function block*, bahasa **LAD**.

### Interface

| Bagian | Nama | Tipe | Isi |
| --- | --- | --- | --- |
| Static | `Mode` | Int | Mode yang diminta |
| Static | `ModeActivate` | Bool | Pulsa satu siklus |
| Temp | `ReqAuto`, `ReqOff` | Bool | Permintaan pindah mode |
| Temp | `tempOut` | Real | Output PID |
| Constant | `MdInactive` | Int, 0 | |
| Constant | `MdAutomatic` | Int, 3 | |

`Mode` harus *Static*, bukan *Temp*, karena PID membaca **dan** menulisnya. `ModeActivate` harus *Static*, karena network 5 membaca nilai siklus sebelumnya.

### Network

| No | Judul | Kondisi → hasil | Alasan |
| --- | --- | --- | --- |
| 1 | Batas setpoint tekanan | `LIMIT` (`PressSpMin`, `DB_Hmi.PressSp`, `PressSpMax`) → `DB_Hmi.PressSp` | Berlaku juga jika nilainya tidak datang dari HMI (U25) |
| 2 | Minta automatic | `Active`, `PidState` == `MdInactive` → coil `ReqAuto` | State 10, 20, dan 30. Saat takeover tidak ada permintaan baru, jadi PID tetap jalan |
| 3 | Minta inactive | `Active` (NC), `PidState` <> `MdInactive` → coil `ReqOff` | Stop juga mengakhiri tuning |
| 4 | Isi mode | Dua rung: `ReqAuto` → `MOVE` `MdAutomatic` → `Mode`. `ReqOff` → `MOVE` `MdInactive` → `Mode` | Hanya ditulis saat diminta. Jika ditulis setiap siklus, tuning tidak bisa dimulai |
| 5 | Pulsa aktivasi | Cabang `ReqAuto` paralel `ReqOff`, lalu `ModeActivate` (NC) → coil `ModeActivate` | PID pindah mode hanya pada tepi naik [M4, hal. 263]. Kontak NC membuat pulsa mati setelah satu siklus, lalu mencoba lagi jika belum berhasil |
| 6 | PID tekanan | `PID_Compact`, *Single instance* `PID_Pressure`. Pin di tabel berikut | |
| 7 | Kecepatan ke pompa | `LIMIT` (`PID_Pressure.Config.OutputLowerLimit`, `tempOut`, `PID_Pressure.Config.OutputUpperLimit`) → `DB_Station.AutoSpeed` | Saat inactive hasilnya 70%, bukan 0% (U24) |

| Pin `PID_Compact` | Tag |
| --- | --- |
| `Setpoint` | `DB_Hmi.PressSp` |
| `Input` | `DB_Station.PT101.Value` |
| `Output` | `#tempOut` |
| `Mode` | `#Mode` |
| `ModeActivate` | `#ModeActivate` |
| `State` | `DB_Station.PidState` |
| `Error` | `DB_Station.PidError` |

Pin lain dikosongkan. Pakai `Input` (Real), bukan `Input_PER`.

**Yang sering salah**

- Menyambung network 7 ke `ENO` `PID_Compact`. `ENO` = 0 saat PID inactive [M4, hal. 276], jadi `AutoSpeed` tidak akan ditulis. Network 7 harus mulai dari power rail.
- Memakai `Output_PER` di `Output`. `Output_PER` berisi 0-27648, bukan persen.

### Konfigurasi `PID_Pressure`

*Technology objects* → `PID_Pressure` → *Configuration*:

| Bagian | Isi |
| --- | --- |
| *Controller type* | *Pressure*, satuan bar. *Invert control logic* tidak dicentang |
| *Set Mode to* | *Automatic mode* |
| *Activate Mode after CPU restart* | **Tidak** dicentang (`RunModeByStartup` = FALSE) |
| *Input / output parameters* | `Input` dan `Output` (bawaannya `Input_PER` dan `Output_PER`) |
| *Process value limits* | 0,0 sampai 10,0 bar |
| *Output value limits* | **70 sampai 100%** |
| *Reaction to error* | *Current value while error is pending* |
| *Substitute output value* | 70,0% [A]. TIA menolak 0,0 karena di bawah batas output. Nilai ini tidak dipakai oleh reaksi error di atas |
| *PID Parameters* → *Enable manual entry* | Dicentang |
| *Controller structure* | PI |
| Gain / waktu integral / derivatif | Awal: 10,0 / 5,0 s / 0,0 s. **Final: 68,63721 / 4,814001 s / 0,0 s** (bagian 17) |
| *Sampling time PID algorithm* | **0,1 s** (bawaannya 1,0 s) |
| *Proportional action weighting*, *Dead zone* | Awal: 1,0 dan 0,0 (bawaan). **Final: 0,8** dan 0,0 |

Tiga nilai berikut diisi di *Configuration* → *Parameter view* → *Other parameters*, kolom *Start value*:

| Tag | Nilai |
| --- | --- |
| `CycleTime.EnEstimation` | FALSE |
| `CycleTime.EnMonitoring` | FALSE |
| `CycleTime.Value` | 0.1 |

### OB30 (`Cyclic100ms`)

| Network | Judul | Isi |
| --- | --- | --- |
| 1 | Kontrol tekanan | `FB_PressureCtrl`, instance `DB_PressureCtrl` |
| 2 | Model plant (hanya simulasi) | `FB_PlantModel`, instance `DB_PlantModel`. Tidak berubah |

Kontrol dipanggil sebelum model, supaya model memakai perintah terbaru.

Setelah compile 0 error dan project disimpan, ekspor kedua blok:

```powershell
& ".\plc\tools\Export-Lad.ps1" -ProjectName BoosterPump -Block FB_PressureCtrl
```

```powershell
& ".\plc\tools\Export-Lad.ps1" -ProjectName BoosterPump -Block Cyclic100ms
```

Ekspor SIMATIC SD untuk blok yang berisi `PID_Compact` berhasil. Hasilnya: [FB_PressureCtrl.s7dcl](../plc/lad/FB_PressureCtrl.s7dcl) dan [Cyclic100ms.s7dcl](../plc/lad/Cyclic100ms.s7dcl).

## 17. Uji dan tuning Tahap 5

Ini uji blok, bukan FAT. Status di rencana FAT tetap **BELUM DIUJI**. Kolom *Simulasi* adalah [S] dengan Kp 10 dan Ti 5 s.

Watch table `WT_PID`: `DB_Hmi.PressSp`, `DB_Station.PT101.Value`, `AutoSpeed`, `PidState`, `PidError`, `PID_Pressure.ErrorBits` (Hex), `PID_Pressure.PIDCtrl.IntegralSum`, dan `DB_Station.State`. Watch table terlalu lambat untuk mencari nilai terendah. Karena itu tekanan direkam dengan *Traces* → `Trace`: 14 sinyal, setiap 100 ms dari OB30, lalu diekspor ke CSV dan dihitung dengan `python sim/analyze_trace.py`.

### Uji

| No | Uji | Diharapkan | Simulasi |
| --- | --- | --- | --- |
| C1 | Setelah download, stasiun STOPPED | `PidState` = 0, `AutoSpeed` = 70, `ErrorBits` = 0 | Sama |
| C2 | Setpoint 5,0, 3,0, lalu 4,0 | Menjadi 4,5, 3,5, lalu 4,0 | Sama |
| C3 | T02: Start pada `Demand` = 12, lalu Stop | Kriteria FAT. `PidState` 0 → 3 → 0 | Puncak 4,35 bar, 48-49 s |
| C4 | T03: `Demand` 10 → 20 | Kriteria FAT | Terendah 3,75 bar, 23 s |
| C5 | T04: `Demand` 20 → 10 | Kriteria FAT | Tertinggi 4,28 bar, 20 s |
| C6 | T05: takeover pada `Demand` = 15 | Kriteria FAT. `PidState` tetap 3 | Terendah 3,62 bar, 29 s |
| C7 | T07: `StuckSpeedA` = 1, `Demand` 10 → 20. Ulangi untuk B | A06 lalu A07, pompa lain jalan | Selisih > 10% setelah 11,3 s, alarm 8,0 s kemudian |
| C8 | T10: changeover pada `Demand` = 20 | Tidak ada A14 | 3,98-4,07 bar |
| C9 | T12: A Manual 100%, `Demand` = 0 | A12, FAULT. Reset berhasil setelah tekanan turun | A12 setelah 31 s, puncak 5,57 bar |
| C10 | T20: A Manual 93%, `Demand` = 0 | A13 tanpa A12 | 5,19 bar |
| C11 | T33: start pada `Demand` = 0, tunggu konstan, lalu 15 | Kriteria FAT, tanpa A14 | Awal 4,43-4,51 bar, terendah 3,49 bar |
| C12 | T18 dan T31: setpoint 4,2, CPU STOP lalu RUN | `PidState` = 0, setpoint tetap 4,2, stasiun STOPPED | Sama |

### Tuning

1. Jalankan C3-C6 dengan Kp 10 dan Ti 5 s. Ini nilai acuan.
2. Stasiun RUNNING stabil pada `Demand` = 15. Mulai *Fine tuning* dari layar *Commissioning*. `Demand` dan setpoint tidak boleh diubah selama tuning.
3. Catat Kp dan Ti yang dihasilkan, kembalikan *Sampling time* ke 0,1 s jika berubah, lalu ulangi C3-C6.
4. Pakai hasil tuning hanya jika C3-C6 memenuhi kriteria **dan** tekanannya lebih cepat stabil. Jika tidak, kembali ke 10 dan 5 s. Kedua hasil dicatat.
5. Nilai yang dipilih harus ditulis juga ke *Start value* di project. Nilai hasil tuning hanya ada di CPU, dan hilang pada download berikutnya yang memakai *Re-initialize*.

**Pretuning tidak dipakai.** Pretuning butuh tekanan di bawah 1,0 bar. Pada start, 1,0 bar sudah terlewati setelah 6,7 s [S], sedangkan ramp VFD sendiri 5 s. Yang terukur terutama ramp VFD, bukan sifat jaringan pipa.

**Rentang aman [S]:** pada model ini, Ti 5 s memenuhi semua kriteria untuk Kp 7 sampai 100, dan Kp 10 untuk Ti 2 sampai 8 s. Model tidak punya noise dan kelambatan seperti pompa nyata, jadi Kp besar di sini tidak berarti aman di lapangan.

**Batasan**

- Batas waktu changeover masih belum ada (bagian 11). PID tidak mengubah hal itu.
- Tuning ini berlaku untuk model, bukan untuk pompa nyata.

### Hasil uji (25 Desember 2026)

Dijalankan di PLCSIM. Waktu stabil = sampai tekanan tetap di dalam setpoint ± 0,1 bar.

| No | Hasil di PLCSIM dengan Kp 10 dan Ti 5 s | Status |
| --- | --- | --- |
| C1 | `PidState` 0, `AutoSpeed` 70, `ErrorBits` 0 | COCOK |
| C2 | 5,0 → 4,5. 3,0 → 3,5. 4,0 → 4,0 | COCOK |
| C3 | Puncak 4,35 bar, stabil 48,0 s. `PidState` 0 → 3 → 0 | COCOK |
| C4 | Terendah 3,75 bar, stabil 23,3 s | COCOK |
| C5 | Tertinggi 4,27 bar, stabil 19,8 s | COCOK |
| C6 | A02 dan A18, B mengambil alih. Terendah 3,62 bar, stabil 28,5 s. `PidState` tetap 3 | COCOK |
| C7 | A06, lalu A07, masing-masing 8,0 s setelah selisih melewati 10%. Pompa lain jalan. Terendah 3,01 bar, A14 tidak muncul | COCOK |
| C8 | 3,98-4,07 bar, pompa bertukar 4,4 s setelah perintah, tanpa alarm | COCOK |
| C9 | A13, lalu A12 pada 5,5 bar, state 90, puncak 5,58 bar. Reset ditolak pada 5,58 bar dan diterima pada sekitar 4,5 bar | COCOK |
| C10 | A13 saja, tekanan berhenti di 5,19 bar | COCOK |
| C11 | Awal 4,47 bar, terendah 3,49 bar, stabil 29,7 s, tanpa A14 | COCOK |
| C12 | Setelah STOP dan RUN: `PidState` 0, stasiun STOPPED, setpoint 4,2, `ModeB` 3, jam operasi tetap ([bukti](img/tahap5/C12_setelah_restart.jpg)) | COCOK |

Rekaman: [C3-C8](img/tahap5/trace_C3-C8_Kp10_Ti5.jpg) ([CSV](data/tahap5/C3-C8_Kp10_Ti5.csv)) dan [C9-C11](img/tahap5/trace_C9-C11.jpg) ([CSV](data/tahap5/C9-C11_Kp10_Ti5.csv)).

### Hasil tuning

*Fine tuning* pada `Demand` = 15 selesai tanpa error ([bukti](img/tahap5/fine_tuning.jpg)): Kp 68,64, Ti 4,81 s, bobot P 0,8. *Sampling time* tetap 0,1 s.

| Uji | Kp 10, Ti 5 s | Kp 68,64, Ti 4,81 s |
| --- | --- | --- |
| C3 start | Puncak 4,35 bar, 48,0 s | Puncak 4,00 bar, 25,4 s |
| C4 `Demand` 10 → 20 | Terendah 3,75 bar, 23,3 s | Terendah 3,92 bar, tidak keluar pita |
| C5 `Demand` 20 → 10 | Tertinggi 4,27 bar, 19,8 s | Tertinggi 4,09 bar, tidak keluar pita |
| C6 takeover | Terendah 3,62 bar, 28,5 s | Terendah 3,62 bar, 8,1 s |
| C8 changeover | 3,98-4,07 bar | 3,99-4,05 bar |
| C11 `Demand` 0 → 15 | Awal 4,47 bar, terendah 3,49 bar, 29,7 s | Awal 4,15 bar, terendah 3,89 bar, 4,8 s |

**Dipakai: hasil tuning.** Semua kriteria terpenuhi dan tekanan lebih cepat stabil. Nilainya sudah ada di *Start value* project, di-download, dan tetap ada setelah CPU STOP dan RUN.

- C7 diulang dengan nilai final: A06 dan A07 tetap muncul 8,0 s setelah selisih melewati 10%. Tekanan terendah 3,13 bar.
- C1, C2, C9, C10, dan C12 tidak diulang. C9 dan C10 berjalan di Manual, jadi tidak memakai PID.
- C11 kedua tidak dimulai dari start, tetapi dari pompa yang sudah jalan. Tekanan awalnya lebih rendah, jadi kedua angka tidak bisa dibandingkan langsung.
- Tekanan terendah C6 tidak berubah, karena ditentukan ramp VFD 5 s, bukan PID.
- **Untuk pompa nyata nilai ini terlalu besar sebelum dibuktikan.** Dengan Kp 68,64, noise 0,01 bar langsung mengubah kecepatan 0,7%. Model tidak punya noise. Di lapangan, mulai lagi dari Kp 10 dan lakukan tuning di sana.

Rekaman setelah tuning: [C3-C6](img/tahap5/trace_C3-C6_FineTuning.jpg) ([CSV](data/tahap5/C3-C6_FineTuning.csv)) dan C7 dan C11 ([CSV](data/tahap5/C7-C11_FineTuning.csv)).

## 18. Perbaikan perintah HMI (setelah FAT)

FAT menemukan 2 dari 61 tekanan Start yang hilang ([06_FAT_Test_Plan.md](06_FAT_Test_Plan.md) bagian 7). Samuel menyetujui perbaikannya pada 28 Desember 2026, lalu dikerjakan di TIA.

**Masalahnya:** HMI bisa menulis bit kapan saja di tengah siklus. Program lama membaca bit itu di beberapa tempat, lalu menghapusnya di akhir siklus. Perintah yang datang di antaranya ikut terhapus.

**Perbaikannya:** setiap bit HMI dibaca **satu kali**, di awal siklus. Bit dihapus hanya jika pembacaan itu bernilai 1. Perintah yang datang sesudahnya tetap tersimpan sampai siklus berikutnya.

| Bagian | Perubahan |
| --- | --- |
| Data | `DB_Cmd` baru, dari `plc/scl/05_Data_Perintah.scl`. Tidak retain. Nama tag sama dengan perintah di `DB_Hmi` |
| `FC_HmiCmd` | Blok LAD baru, dipanggil di **network 1** OB1. Network OB1 yang lama bergeser satu |
| `FB_Alarms` | `CmdReset` (7 kontak) dan `CmdAck` dibaca dari `DB_Cmd`. Network 22 dihapus |
| `FB_DutyStandby` | `CmdChangeover` (network 5 dan 6) dibaca dari `DB_Cmd` |
| `FB_Station` | `CmdStart`, `CmdStop`, `CmdReset`, dan pin perintah kedua pompa dibaca dari `DB_Cmd`. Network 22 dihapus |
| `FB_PumpVFD` | Tidak berubah. Network 25 sekarang menghapus salinannya, bukan bit HMI |
| HMI | Tidak berubah |

### Network `FC_HmiCmd`

Setiap rung punya bentuk yang sama: kontak `DB_Hmi.x` → coil `DB_Cmd.x` → coil `R` `DB_Hmi.x`.

| No | Judul | Rung (satu per tag) | Alasan |
| --- | --- | --- | --- |
| 1 | Perintah stasiun | `CmdStart`, `CmdStop`, `CmdChangeover`, `CmdReset`, `CmdAck` | Bit HMI dibaca satu kali. Coil `R` memakai hasil baca yang sama, jadi tidak bisa menghapus perintah yang belum terbaca |
| 2 | Perintah P-101A | `ManStartA`, `ManStopA`, `ServiceResetA` | Sama |
| 3 | Perintah P-101B | `ManStartB`, `ManStopB`, `ServiceResetB` | Sama |

**Yang sering salah:** coil `DB_Cmd.x` harus coil biasa, bukan `S`. Dengan coil biasa, salinannya kembali 0 pada siklus berikutnya.

Rancangan ini sudah dicoba di PC: 11 perintah, masing-masing ditulis di 4 titik dalam siklus, semuanya terbaca tepat satu siklus [S] (`python sim/test_tahap4.py`).

### Hasil di TIA dan PLCSIM

Dikerjakan pada 28 Desember 2026.

| Pemeriksaan | Hasil |
| --- | --- |
| *Software (rebuild all)* | 0 error, 0 warning ([bukti](img/fat/Perbaikan_compile.jpg)) |
| Gambar ladder | [`FC_HmiCmd`](img/fat/Perbaikan_FC_HmiCmd.jpg), [OB1](img/fat/Perbaikan_OB1.jpg) |
| *Cross-references* `DB_Hmi` | Kelima `Cmd...` hanya dipakai `FC_HmiCmd` dan HMI |
| *Cross-references* `DB_Cmd` | Kelima `Cmd...` ditulis `FC_HmiCmd` dan dibaca di network yang disebut di tabel atas ([bukti](img/fat/Perbaikan_DB_Cmd_pemakai.jpg)) |
| Perintah manual dan reset servis | Operand pin diperiksa di layar, dan keenam tombolnya bekerja di PLCSIM |
| 200 tekanan Start | 200 terbaca. Sebelum perbaikan 59 dari 61 |
| Uji ulang FAT | 20 uji lulus, lihat [06_FAT_Test_Plan.md](06_FAT_Test_Plan.md) bagian 8 |
| Ekspor ke `plc/lad` | Selesai, 28 Desember 2026: `Main` 6 network, `FC_HmiCmd` 3, `FB_Alarms` 21, `FB_DutyStandby` 14, `FB_Station` 21. Dibanding ekspor lama, yang berbeda hanya perubahan di tabel atas |
| Perintah di hasil ekspor | Ke-11 perintah `DB_Hmi` hanya muncul di `FC_HmiCmd`. Blok lain hanya memakai `DB_Hmi` untuk mode, `PressSp`, dan `ManSpeed` |

## 19. Rujukan

| Kode | Dokumen | Dipakai untuk |
| --- | --- | --- |
| M4 | [SIMATIC PID control Function Manual](https://support.industry.siemens.com/cs/ww/en/view/108210036), A5E35300227-AJ, 11/2025 | `PID_Compact` V3.0 (hal. 52, 104, 263, 276) |
| M5 | [Programming Guideline for S7-1200/1500](https://support.industry.siemens.com/cs/ww/en/view/81318674), Entry-ID 81318674, V1.6, 12/2018 | Retain di FB (hal. 18) dan retain per tag (hal. 64) |
| M6 | [SR: Set/reset flip-flop, STEP 7 Safety V20](https://docs.tia.siemens.cloud/r/de-de/v20/anweisungen-step-7-safety-v20/bitverknupfungen/kop/sr-flipflop-setzen/rucksetzen-step-7-safety-v20) | `R1` dominan. Halaman ini untuk versi Safety. Versi standar **belum diverifikasi** di manual, jadi dicek dengan F1 di TIA |
