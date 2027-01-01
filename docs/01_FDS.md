# 01 · Functional Design Specification (FDS)

**Proyek:** Booster Pump Station (duty/standby + VFD)
**Platform:** SIMATIC S7-1500, S7-PLCSIM V20, KTP900 Basic, TIA Portal V20
**Versi dokumen:** 1.8 · 28 Desember 2026 · **Status:** v1.6 disetujui Samuel. v1.7 menambah U34 (`FC_HmiCmd` dan `DB_Cmd`), disetujui Samuel pada 28 Desember 2026. v1.8 mengganti asumsi arus motor dengan data katalog, disetujui Samuel bersama Tahap 7 pada 28 Desember 2026

FDS menjelaskan *apa* yang dilakukan sistem kontrol, sebelum ladder digambar. Dokumen ini menjadi dasar uji FAT ([06_FAT_Test_Plan.md](06_FAT_Test_Plan.md)). Perubahan terhadap brief dirangkum di bagian 18.

| Tanda | Arti |
| --- | --- |
| **[A]** | Asumsi desain, boleh diubah dengan alasan |
| **[S]** | Hasil simulasi Python, bukan hasil uji PLC |
| **[M1]**-**[M4]** | Fakta dari manual, lihat bagian 20 |

---

## 1. Deskripsi proses

Stasiun menjaga tekanan header air pabrik tetap **4,0 bar** walaupun pemakaian berubah antara 0 dan 20 m³/h. Dua pompa identik memakai VFD. Satu pompa bekerja (*duty*), satu siaga (*standby*). Jika duty gagal, standby mengambil alih otomatis.

![Diagram proses: tangki TK-101, pompa P-101A dan P-101B, header, dan pemakai](img/readme/proses.svg)

## 2. Daftar peralatan

| Tag | Deskripsi | Data desain | Blok PLC |
| --- | --- | --- | --- |
| TK-101 | Tangki suplai | Tinggi 3,0 m [A] | - |
| P-101A/B | Pompa sentrifugal, masing-masing 100% kapasitas | 20 m³/h pada 4,8 bar, shut-off 6,0 bar [A] | `FB_PumpVFD` |
| M-101A/B | Motor induksi 3 fasa | 5,5 kW, 380 V. Acuan: Siemens 1LE1001-1CB03-4AA4, 11,3 A pada 400 V [E1] | - |
| VFD-101A/B | SINAMICS G120X 5,5 kW, PROFINET, telegram 1 | Output 13,2 A dan input 12,0 A pada 400 V (LO) [M2]. Ramp 5 s untuk 0-100% [A] | `FB_PumpVFD` |
| V-101 | Bejana tekan | 40 L/bar [A] | - |
| PT-101 | Tekanan header | 0-10 bar, 4-20 mA | `FB_AnalogIn` |
| LT-101 | Level tangki | 0-3 m, 4-20 mA | `FB_AnalogIn` |
| FT-101 | Flow ke pemakai | 0-40 m³/h, 4-20 mA | `FB_AnalogIn` |

Arus motor pada 380 V sekitar 11,9 A (11,3 x 400 / 380). Arus output VFD (13,2 A) lebih besar, jadi ukurannya cukup. Arus motor diambil dari katalog pada Tahap 7. Pada instalasi nyata, pakai nameplate motor yang dibeli. Perhitungan dan sumber [E1]: [electrical/README.md](electrical/README.md).

Daftar I/O lengkap: [02_IO_List.csv](02_IO_List.csv).

## 3. Struktur program

| Blok | Bahasa | Tugas |
| --- | --- | --- |
| `OB1 Main` | LAD | Berurutan: `FC_HmiCmd` (U34), input analog, `FB_Alarms`, lalu `FB_Station` (U16) |
| `OB30` (100 ms) | LAD | `FB_PressureCtrl`, lalu `FB_PlantModel` |
| `OB100` | LAD | Nilai awal: stasiun STOPPED, semua perintah mati |
| `FC_HmiCmd` | LAD | Menyalin perintah HMI ke `DB_Cmd` satu kali per siklus, lalu menghapus bit HMI yang sudah terbaca |
| `FB_AnalogIn` | LAD | Scaling, deteksi sinyal rusak, batas HH/H/L/LL dengan hysteresis |
| `FB_PumpVFD` | LAD | Mode, interlock, STW1/ZSW1, supervisi, jam operasi. Satu blok, dua instance |
| `FB_DutyStandby` | LAD | Pemilihan duty, takeover, changeover |
| `FB_Station` | LAD | State stasiun. Memanggil `FB_DutyStandby` dan dua instance `FB_PumpVFD` |
| `FB_PressureCtrl` | LAD | Pembungkus `PID_Compact` V3.0 |
| `FB_Alarms` | LAD | Latch, acknowledge, reset, sirine, lampu |
| `FB_PlantModel` | SCL | Model proses, model VFD, fault injection |

| Data | Isi |
| --- | --- |
| `DB_IO` | Semua sinyal lapangan. Logika tidak membaca `%I`/`%Q` langsung |
| `DB_Pumps` | `A` dan `B`, masing-masing bertipe `UDT_PumpVFD` |
| `DB_Station` | State, duty, status changeover, output PID, nilai proses (`UDT_AnalogIn`) |
| `DB_Param` | Semua parameter (bagian 14) |
| `DB_Alarms` | `Word1`, `Word2`, dan status A01-A23 (`UDT_AlarmWord1`, `UDT_AlarmWord2`) |
| `DB_Hmi` | Perintah dan setpoint dari HMI |
| `DB_Cmd` | Salinan perintah HMI untuk satu siklus. Semua blok membaca perintah dari sini. Tidak retain |
| `DB_Sim` | Pemakaian, sinyal panel, dan fault injection |

## 4. Mode operasi pompa

| Mode | Nilai `Mode` | Pengendali | Interlock |
| --- | --- | --- | --- |
| Auto | 1 | Stasiun | Aktif |
| Manual | 2 | Tombol start/stop dan kecepatan di layar Pompa | **Tetap aktif** |
| Out of Service | 3 | Tidak ada, untuk perawatan | Perintah jalan selalu mati |

- Mode Manual **tidak bergantung pada state stasiun**. Pompa manual bisa jalan saat stasiun STOPPED atau FAULT, selama tidak ada interlock.
- Tidak ada bypass interlock dari HMI.
- Perpindahan mode selalu menghentikan pompa itu. Pompa tidak ikut membawa perintah jalan dari mode sebelumnya [A]. Alasan: operator harus sadar saat menyalakan pompa.
- Jika duty dipindah ke Manual atau Out of Service saat RUNNING, standby mengambil alih.
- Perintah jalan manual dihapus oleh interlock. Setelah interlock hilang, operator harus menekan start lagi.
- Kecepatan manual dibatasi 50-100% [A].
- Pada Out of Service, alarm pompa tersebut (fault VFD, breaker, komunikasi) tidak dimunculkan [A]. Alasan: teknisi memang mematikan breaker saat perawatan.

## 5. State stasiun (`FB_Station`)

| No | State | Aksi | Transisi |
| --- | --- | --- | --- |
| 0 | STOPPED | Pompa Auto mati, PID inactive | Start **dan** permissive terpenuhi -> 10 |
| 10 | STARTING | Pilih duty, jalankan pompa duty, PID automatic | Feedback jalan -> 20. Duty gagal -> 30, atau 90 jika standby tidak tersedia (U17) |
| 20 | RUNNING | PID mengatur kecepatan duty | Duty tidak tersedia -> 30 (takeover), atau 90 jika standby juga tidak tersedia (U17). Changeover diterima -> 30 (`ChgActive` = 1) |
| 30 | TAKEOVER | Takeover: tukar duty, jalankan pompa lain. Changeover: lihat bagian 7 | Feedback pompa baru -> 20. Pompa lain tidak tersedia -> 90 |
| 90 | FAULT | Pompa Auto mati, PID inactive | Semua alarm kritis sudah hilang **dan** reset -> 0 |

**Prioritas, dari yang tertinggi:**

1. Alarm kritis selain A16 -> FAULT.
2. A16 (level sangat rendah) -> STOPPED. Jika sudah FAULT, tetap FAULT.
3. Stop dari HMI atau panel -> STOPPED. Tidak berlaku di FAULT.
4. Transisi lain pada tabel.

Stasiun tidak pernah start sendiri. Setelah interlock hilang, reset, atau CPU restart, operator harus menekan Start.

Tombol stop panel (`LocalStop`) juga menghentikan pompa manual [A]. Alasan: tombol fisik di panel harus menghentikan semuanya. Tombol Stop di HMI hanya menghentikan stasiun.

## 6. Permissive start

| Syarat | Sumber |
| --- | --- |
| Tidak ada alarm kritis yang aktif atau masih di-latch | `FB_Alarms` |
| E-stop sehat | `EStopOk` = 1 |
| Tombol stop panel tidak ditekan | `LocalStop` = 1 |
| Level di atas 0,6 m | LT-101 |
| Minimal satu pompa tersedia | `DB_Pumps.A/B.Available` |

Jika syarat belum terpenuhi, perintah start diabaikan dan HMI menampilkan syarat yang kurang.

## 7. Duty/standby (`FB_DutyStandby`)

**Pompa tersedia** (`Available`) jika mode Auto, tidak fault, breaker tertutup, komunikasi sehat, dan tidak ada interlock.

### Rotasi

- Duty bergantian pada setiap start baru. `DutyB` disimpan retain (0 = A, 1 = B), dengan nilai awal B, sehingga start pertama memakai A.
- Jika pompa yang mendapat giliran tidak tersedia, pompa lain yang dipakai.

### Takeover

1. Terjadi jika pompa **duty** tidak tersedia. Fault pada standby tidak mengubah state, cukup memunculkan A18.
2. Pompa yang gagal dihentikan dan fault-nya di-latch.
3. Pompa lain menjadi duty, start, dan menerima output PID yang sedang berjalan.
4. Jika pompa lain juga tidak tersedia, muncul A08 dan stasiun ke FAULT.

### Changeover oleh operator

| Langkah | Kondisi | Aksi |
| --- | --- | --- |
| 1 | RUNNING dan standby tersedia | Changeover diterima, state 30, `ChgActive` = 1 |
| 1b | Standby **tidak** tersedia | Ditolak. State tetap 20 dan HMI menampilkan alasannya |
| 2 | Pompa baru start | Kedua pompa menerima output PID yang sama |
| 3 | Selisih kecepatan pompa baru dan setpoint <= 5% [A] | Duty bertukar, pompa lama berhenti, state 20 |
| 4a | Pompa baru gagal sebelum langkah 3 | Pompa lama tetap duty, state 20. Muncul alarm pompa baru dan A18. **Tidak** ke FAULT |
| 4b | Pompa lama gagal sebelum langkah 3 | Diperlakukan sebagai takeover ke pompa baru |

Alasan langkah 3 memakai kecepatan, bukan feedback jalan: feedback muncul saat pompa masih lambat. Jika pompa lama dimatikan saat itu, tekanan turun.

## 8. Antarmuka VFD (PROFIdrive telegram 1)

G120X mendukung standard telegram 1 dengan dua word di setiap arah [M1, hal. 8-9].

| Arah | Word | Isi |
| --- | --- | --- |
| PLC -> VFD | `STW1` | Control word 1 |
| PLC -> VFD | `NSOLL_A` | Setpoint kecepatan, `16#4000` (16384) = 100% x p2000 |
| VFD -> PLC | `ZSW1` | Status word 1 |
| VFD -> PLC | `NIST_A` | Kecepatan aktual, `16#4000` = 100% x p2000 |

### Control word yang dipakai

| Nilai | Arti | Kapan |
| --- | --- | --- |
| `16#047E` | Siap, OFF1 | Berhenti normal, melambat mengikuti ramp |
| `16#047F` | Jalan | Perintah jalan |
| `16#04FE` | Acknowledge fault | Pulsa 0,5 s [A] saat reset, hanya jika ZSW1 bit 3 = 1 |

| Bit STW1 | Arti jika 1 [M1, hal. 9] | `047E` | `047F` | `04FE` |
| --- | --- | --- | --- | --- |
| 0 | ON (tepi naik) / 0 = OFF1 | 0 | 1 | 0 |
| 1 | Tidak OFF2 | 1 | 1 | 1 |
| 2 | Tidak OFF3 | 1 | 1 | 1 |
| 3 | Enable operation | 1 | 1 | 1 |
| 4 | Enable ramp-function generator | 1 | 1 | 1 |
| 5 | Lanjutkan ramp-function generator | 1 | 1 | 1 |
| 6 | Enable setpoint | 1 | 1 | 1 |
| 7 | Acknowledge fault (tepi naik) | 0 | 0 | 1 |
| 10 | Dikendalikan PLC | 1 | 1 | 1 |
| 11 | Balik arah | 0 | 0 | 0 |

Bit 0 dan bit 7 bekerja pada **tepi naik**. Karena itu VFD harus menerima `16#047E` dulu sebelum `16#047F`, termasuk setelah fault.

### Status word yang dipakai

| Bit ZSW1 | Arti | Dipakai untuk | Rujukan |
| --- | --- | --- | --- |
| 2 | Operation enabled | Feedback jalan (`Running`) | [M1, hal. 10] |
| 3 | Fault aktif | A02 / A03 | [M1, hal. 10] |
| 6 | Switch-on inhibited | Diagnosa di layar Pompa | [M1, hal. 10] |
| 0, 1, 7 | Siap switch-on, siap operasi, warning | Tampilan saja, tidak dipakai di logika | **Belum diverifikasi** untuk G120X |

`NSOLL_A` = kecepatan (%) x 163,84. Saat pompa berhenti, `NSOLL_A` = 0.

## 9. Supervisi pompa (`FB_PumpVFD`)

| Kondisi | Batas | Akibat | Alarm |
| --- | --- | --- | --- |
| ZSW1 bit 3 = 1 | Langsung | Fault | A02 / A03 |
| Perintah jalan ada, `Running` = 0 | 3 s [A] | Fault gagal start | A04 / A05 |
| Selisih `NSOLL_A` dan `NIST_A` > 10% saat jalan | 8 s [A], dihitung sejak selisih melewati 10% | Fault deviasi | A06 / A07 |
| `BreakerOk` = 0 | Langsung | Fault breaker | A20 / A21 |
| `VfdCommOk` = 0 dan `BreakerOk` = 1 | 1 s [A] | Fault komunikasi | A22 / A23 |

- Batas 8 s lebih lama dari ramp 5 s, supaya akselerasi normal tidak dianggap fault.
- A22/A23 ditahan saat breaker terbuka. Alasan: VFD tanpa daya pasti putus komunikasi, jadi satu penyebab cukup satu alarm.
- Fault di-latch sampai operator menekan Reset dan penyebabnya sudah hilang.
- `VfdCommOk` pada hardware berasal dari diagnosa PROFINET, misalnya instruksi `DeviceStates` (**belum diverifikasi**). Pada simulasi berasal dari `DB_Sim`.

**Jam operasi** dihitung dalam detik (`DInt`), bukan jam (`Real`). Alasan: pada nilai 2000 jam, `Real` tidak cukup teliti untuk menambah satu siklus kecil. Ada dua hitungan: total, dan sejak servis terakhir. Yang kedua dinolkan dari layar Pompa dan menjadi dasar A19.

## 10. Input analog (`FB_AnalogIn`)

`Nilai = Raw / 27648 x rentang`, dibatasi antara 0 dan nilai maksimum rentang.

| Raw | Arus pada 4-20 mA | Arti [M3, hal. 72] |
| --- | --- | --- |
| 32767 | > 22,81 mA | Overflow |
| 27649 sampai 32511 | sampai 22,81 mA | Overshoot range |
| 0 sampai 27648 | 4-20 mA | Rentang normal |
| -4864 sampai -1 | mulai 1,185 mA | Undershoot range |
| -32768 | < 1,185 mA | Underflow |

**Sinyal rusak** (`Bad`) jika `Raw` > 32511 atau `Raw` < -691 selama 1 s.

- -691 setara 3,6 mA: (3,6 - 4) / 16 x 27648 = -691. Nilai 3,6 mA dipilih [A] karena modul juga menyediakan 3,6 mA sebagai batas deteksi kabel putus [M3, hal. 30].
- Batas ini berlaku untuk A09, A10, dan A11.
- Selama sinyal di luar rentang, blok **menahan nilai valid terakhir** [A]. Alasan: tanpa ini, kabel LT-101 yang putus akan terbaca 0 m dan memunculkan A16, padahal penyebabnya A10.

Rencana modul [A]: AI 8xU/I/RTD/TC ST (6ES7531-7KF00-0AB0), diagnosa *Wire break* aktif.

| Hysteresis [A] | Nilai |
| --- | --- |
| Tekanan (A12-A15) | 0,1 bar |
| Level (A17) | 0,05 m |
| Level (A16) | Muncul pada 0,3 m, hilang di atas 0,6 m |

## 11. PID tekanan (`FB_PressureCtrl`)

Memakai `PID_Compact` V3.0 di OB30, seperti yang lulus pada G0-2.

| Parameter | Nilai |
| --- | --- |
| Setpoint | 4,0 bar, batas 3,5-4,5 bar [A] |
| Output | 70-100% kecepatan [A] |
| Gain Kp | 68,64 %/bar, hasil *Fine tuning* di PLCSIM (U27). Nilai awal 10 [S] |
| Waktu integral Ti | 4,81 s, hasil *Fine tuning* di PLCSIM (U27). Nilai awal 5 s [S] |
| Bobot P (*Proportional action weighting*) | 0,8, hasil *Fine tuning* (U27). Nilai awal 1,0 |
| Derivatif Td | 0 |
| Siklus OB30 | 100 ms |
| *Sampling time PID algorithm* (`Retain.CtrlParams.Cycle`) | 0,1 s [A] |
| `RunModeByStartup` | FALSE |
| Reaksi saat error | *Current value while error is pending* [A] |
| *Substitute output value* | 70% [A]. TIA menolak nilai di bawah batas output |

- **Batas setpoint** 3,5-4,5 bar menjaga jarak dari A14 (3,0 bar) dan A13 (5,0 bar).
- **Output minimum 70%** menjaga pompa tetap dekat ke kecepatan kerja. Pada pemakaian 0 -> 15 m³/h, tekanan terendah 3,50 bar, dibanding 2,98 bar dengan minimum 50% [S].
- **Sampling time** bawaan 1,0 s [M4, hal. 271] sepuluh kali lebih lambat dari OB30. Nilai 0,1 s disamakan dengan OB30. Fine tuning di PLCSIM tidak mengubah nilai ini.
- **`RunModeByStartup` = FALSE**, karena bawaannya PID kembali ke mode terakhir setelah STOP ke RUN [M4, hal. 274]. Pada G0-2 perilaku ini memang terlihat. Stasiun ini harus mulai dalam keadaan inactive.
- **Automatic** (mode 3) saat state 10, 20, dan 30. **Inactive** (mode 0) saat state 0 dan 90. Pada inactive, output selalu 0,0 walaupun batas bawahnya 70% [M4, hal. 274].
- **Integral** dibatasi oleh V3.0, bukan hanya dihentikan saat output jenuh [M4, hal. 93]. Rinciannya tidak ditulis di manual, tetapi terbaca dari rekaman PLCSIM: integral berhenti selama output jenuh. Model di `sim/` memakai perilaku itu dan cocok dengan rekaman.
- **Saat mulai automatic**, integral diisi otomatis (`IntegralResetMode` = 4, bawaan) [M4, hal. 282]. Di PLCSIM, output awalnya selalu berada di dalam 70-100% (uji C3).
- **Kecepatan ke pompa** (`AutoSpeed`) selalu 70-100%, juga saat PID inactive (U24).
- **Waktu siklus** PID diisi tetap 0,1 s dan pengawasannya dimatikan, khusus untuk PLCSIM [M4, hal. 104] (U26).
- Batas output tetap 70-100%. V3.0 mengizinkan batas ini diubah saat automatic [M4, hal. 267], tetapi stasiun ini tidak membutuhkannya.
- Saat takeover, PID tetap automatic dan outputnya dialihkan ke pompa baru.
- **Reaksi error**: PID tetap jalan jika ada error sesaat. Siemens memperingatkan bahwa pilihan ini bisa merusak sistem jika batas proses dilanggar [M4, hal. 86]. Di sini risikonya ditahan oleh A09 dan A12-A15, yang bekerja di luar PID.
- Pretuning butuh selisih setpoint dan nilai proses lebih dari 30% rentang input [M4, hal. 274]. Dengan rentang 0-10 bar, pretuning hanya bisa mulai saat tekanan di bawah 1,0 bar.

## 12. Interlock

Matriks lengkap: [03_Cause_Effect.csv](03_Cause_Effect.csv).

| Penyebab | P-101A | P-101B | Stasiun | Reset |
| --- | --- | --- | --- | --- |
| E-stop (A01) | Stop | Stop | FAULT | Manual |
| Level <= 0,3 m (A16) | Stop | Stop | STOPPED | Otomatis di atas 0,6 m |
| Tekanan >= 5,5 bar (A12) | Stop | Stop | FAULT | Manual |
| Tekanan <= 2,0 bar selama 10 s (A15) | Stop | Stop | FAULT | Manual |
| Sinyal PT-101 atau LT-101 rusak (A09, A10) | Stop | Stop | FAULT | Manual |
| Fault pompa duty | Stop | Ambil alih | TAKEOVER | Manual |
| Fault pompa standby | - | Stop | Tetap RUNNING, A18 | Manual |
| Kedua pompa tidak tersedia (A08) | Stop | Stop | FAULT | Manual |

- Lima baris pertama berlaku untuk pompa Auto **dan** Manual.
- A08 menghentikan stasiun, tetapi tidak menghentikan pompa Manual. Alasan: Manual tidak bergantung pada state stasiun.
- Baris "Fault pompa duty" ditulis untuk A sebagai duty. Jika B yang duty, kolomnya bertukar.

> **Batas simulasi:** E-stop di proyek ini hanya sinyal ke PLC standar. Pada panel nyata, E-stop harus memutus daya atau STO lewat safety relay atau F-CPU, bukan lewat program ini.

## 13. Alarm (`FB_Alarms`)

Daftar lengkap 23 alarm: [04_Alarm_List.csv](04_Alarm_List.csv).

| Prioritas | Di-latch | Akibat | Sirine |
| --- | --- | --- | --- |
| Kritis | Ya, kecuali A16 | Stasiun FAULT (A16: STOPPED) | Ya, sampai acknowledge |
| Tinggi | Ya | Fault pompa | Tidak |
| Peringatan | Tidak | Tidak ada | Tidak |
| Info | Tidak | Tidak ada | Tidak |

- **Acknowledge** mematikan sirine (`Horn`). Tanda "sudah dilihat" per alarm diurus HMI (U19). Alarm tidak hilang.
- **Reset** menghapus latch, hanya jika penyebabnya sudah hilang. Reset sekaligus melakukan acknowledge [A].
- **A08** hanya dinilai pada state 10, 20, atau 30. Latch-nya bisa di-reset setelah stasiun berhenti, walaupun pompa masih fault (U20).
- **A14 dan A15** hanya dinilai pada state 10, 20, atau 30, setelah tekanan pernah mencapai 3,8 bar **atau** 90 s sejak start. Tanpa aturan ini, keduanya muncul di setiap start.
- **A18** hanya dinilai pada state RUNNING.
- **Lampu:** `LampRun` menyala jika minimal satu pompa jalan [A]. `LampFault` menyala jika ada alarm kritis atau tinggi [A].

## 14. Parameter (`DB_Param`)

Semua nilai ini tidak ditulis langsung di rung.

| Tag | Nilai | Satuan | Dipakai untuk |
| --- | --- | --- | --- |
| `PressSpMin` / `PressSpMax` | 3,5 / 4,5 [A] | bar | Batas setpoint. Nilai awal setpoint 4,0 bar ada di `DB_Hmi.PressSp` (U25) |
| `PressHH` | 5,5 | bar | A12, 0,5 s |
| `PressH` | 5,0 | bar | A13, 2 s |
| `PressL` | 3,0 | bar | A14, 10 s |
| `PressLL` | 2,0 | bar | A15, 10 s |
| `PressArm` | 3,8 | bar | Syarat aktif A14 dan A15 |
| `PressArmTime` | 90 | s | Syarat aktif A14 dan A15 |
| `PressHyst` | 0,1 [A] | bar | Hysteresis tekanan |
| `LevelLL` | 0,3 | m | A16, 1 s |
| `LevelReset` | 0,6 | m | A16 hilang, permissive start |
| `LevelL` | 0,8 | m | A17, 5 s |
| `LevelHyst` | 0,05 [A] | m | Hysteresis A17 |
| `RawMin` / `RawMax` | -691 [A] / 32511 | - | A09-A11, 1 s |
| `StartTimeout` | 3 [A] | s | A04, A05 |
| `SpeedDevMax` | 10 [A] | % | A06, A07 |
| `SpeedDevTime` | 8 [A] | s | A06, A07 |
| `CommTimeout` | 1 [A] | s | A22, A23 |
| `ChgSpeedTol` | 5 [A] | % | Changeover langkah 3 |
| `ManSpeedMin` / `ManSpeedMax` | 50 / 100 [A] | % | Kecepatan manual |
| `ServiceHours` | 2000 [A] | h | A19 |
| `BadTime` | 1 | s | A09-A11 (U14) |
| `PressLLReset` | 2,1 [A] | bar | A15 hilang (U14) |
| `PressRange` / `LevelRange` / `FlowRange` | 10 / 3 / 40 | bar / m / m³/h | Rentang transmitter (U14) |
| `AckPulse` | 0,5 [A] | s | Acknowledge fault VFD |
| `PressHHTime`, `PressHTime`, `PressLTime`, `PressLLTime` | 0,5 / 2 / 10 / 10 | s | Delay A12-A15 (U21) |
| `LevelLLTime`, `LevelLTime`, `StbyTime` | 1 / 5 / 2 | s | Delay A16-A18 (U21) |
| `MsgTime` | 5 [A] | s | Lama pesan "ditolak" di HMI (U21) |

## 15. HMI dan data retain

Tiga layar: **Overview**, **Pompa** (A dan B berdampingan), dan **Alarm**. Gaya visualnya realistis dengan peralatan 3D, sesuai [gambar konsep](img/hmi/overview_konsep.png). Rinciannya ada di [05_HMI_Spec.md](05_HMI_Spec.md).

| Perintah (`DB_Hmi`) | Layar | Perilaku |
| --- | --- | --- |
| `CmdStart`, `CmdStop`, `CmdChangeover`, `CmdReset` | Overview | Pulsa. PLC menghapusnya setelah dibaca |
| `CmdAck` | Alarm | Pulsa |
| `PressSp` | Overview | Dibatasi 3,5-4,5 bar di HMI **dan** PLC |
| `ModeA` / `ModeB` | Pompa | 1, 2, atau 3 |
| `ManStartA/B`, `ManStopA/B`, `ManSpeedA/B` | Pompa | Hanya berlaku di mode Manual |
| `ServiceResetA/B` | Pompa | Menolkan jam sejak servis |

| Data | Retain | Alasan |
| --- | --- | --- |
| Jam operasi, `DutyB`, mode pompa, `PressSp` | Ya | Tidak boleh hilang saat daya padam |
| State, perintah jalan, latch alarm, `ChgActive` | **Tidak** | CPU harus mulai dalam keadaan STOPPED |

Setelah CPU restart, alarm yang penyebabnya masih ada akan muncul lagi.

## 16. Model plant (`FB_PlantModel`) dan `DB_Sim`

```
n        = kecepatan pompa (0..1), dibatasi ramp 5 s
Qpompa   = sqrt((6,0*n^2 - P) / 0,003)     jika 6,0*n^2 > P, selain itu 0   [m3/h]
Qpakai   = Demand * sqrt(P / 4,0)                                           [m3/h]
dP/dt    = (Qpompa_A + Qpompa_B - Qpakai) * (1000/3600) / 40                [bar/s]
PT-101   = P dengan lag 0,3 s
```

- Setiap panggilan OB30 dihitung dengan **10 langkah 10 ms**. Langkah 100 ms berisiko tidak stabil saat flow mendekati nol.
- Nilai mentah dibatasi -32768 sampai 32767 sebelum diubah ke INT. Pada `Demand` = 60, FT-101 melewati 40 m³/h sesaat, jadi A11 boleh muncul sebentar.
- Saat pompa berhenti dan `Demand` = 0, tekanan **tidak turun** karena tidak ada aliran keluar. Setelah uji tekanan tinggi, `Demand` harus dinaikkan dulu supaya A12 bisa di-reset.

| Tag `DB_Sim` | Nilai awal | Fungsi |
| --- | --- | --- |
| `Demand` | 10 [A] | Pemakaian pada 4,0 bar, 0-60 m³/h. 60 = pipa bocor |
| `ForceLevel` | 2,0 [A] | Level tangki (m). Model mengikuti nilai ini |
| `EStopOk`, `LocalStop` | 1 | Kontak NC, 1 = sehat |
| `LocalStart` | 0 | Tombol NO |
| `BreakerOkA`, `BreakerOkB` | 1 | 1 = breaker tertutup |
| `VfdCommOkA`, `VfdCommOkB` | 1 | 0 = PROFINET putus. ZSW1 dan NIST_A menjadi 0 |
| `FaultVfdA`, `FaultVfdB` | 0 | ZSW1 bit 3 = 1 |
| `NoStartA`, `NoStartB` | 0 | ZSW1 bit 2 tetap 0 |
| `StuckSpeedA`, `StuckSpeedB` | 0 | Kecepatan aktual tertahan |
| `BreakPT101`, `BreakLT101`, `BreakFT101` | 0 | Raw = -32768 (0 mA) |
| `ActPress`, `ActFlow`, `ActSpeedA`, `ActSpeedB` | - | Hanya tampilan: nilai sebenarnya di model |

Model VFD disederhanakan [A]:

| Perilaku | Di model | Alasan |
| --- | --- | --- |
| Fault dan OFF2 | Pompa melambat dengan ramp 5 s, sama seperti OFF1 | Inersia pompa tidak dimodelkan |
| ZSW1 bit 2 | Tetap 1 selama ramp OFF1. Langsung 0 saat fault, OFF2, atau daya hilang | VFD tidak beroperasi lagi walaupun pompa masih meluncur |
| Start | Hanya pada tepi naik STW1 bit 0 | VFD tidak boleh start sendiri setelah fault atau daya kembali |
| Fault | Tersimpan sampai tepi naik STW1 bit 7, atau sampai breaker dibuka | Saat breaker dibuka, VFD kehilangan daya |
| Breaker terbuka | Komunikasi ikut putus | Elektronik VFD dianggap memakai daya yang sama |

Kode, cara compile, dan uji di TIA: [plc/scl/README.md](../plc/scl/README.md).

## 17. Batasan versi 1

| Batasan | Dampak | Rencana |
| --- | --- | --- |
| Tidak ada sleep mode | Saat pemakaian nol, pompa tetap jalan tanpa aliran. Pada pompa nyata, air di dalam pompa memanas. Tekanan juga bisa bertahan sekitar 4,4 bar [S] karena tidak ada aliran yang menurunkannya | Versi 2. Pada instalasi nyata perlu jalur aliran minimum |
| Tidak ada lead/lag | Pemakaian di atas kapasitas satu pompa membuat tekanan turun | Versi 2 |
| E-stop hanya lewat PLC standar | Bukan fungsi safety | Dijelaskan di README dan diagram elektrikal |
| Semua uji memakai model | Tuning PID tidak langsung berlaku untuk pompa nyata | Dijelaskan di README |

## 18. Perubahan terhadap brief

Disetujui Samuel pada 25 Desember 2026.

| ID | Bagian brief | Perubahan | Bagian FDS |
| --- | --- | --- | --- |
| K2 | 7.1, 9 | Manual tidak bergantung pada state stasiun, A08 hanya di state 10, 20, 30 | 4, 13 |
| K3 | 2, 4 | OPC UA dicoret, termasuk dari versi 2 | - |
| K4, K22 | 11 | Tiga layar, visual realistis | 15 |
| K5 | 5 | VFD acuan SINAMICS G120X 5,5 kW | 2, 8 |
| K6, K8 | 7.3 | Changeover bisa ditolak, dan pompa lama berhenti berdasarkan kecepatan | 7 |
| K7 | 7.7 | Takeover hanya jika pompa duty yang fault | 7, 12 |
| K9 | 12, 15 | T07 di Tahap 5 dengan perubahan pemakaian | FAT |
| K10 | 7.6 | Batas setpoint 3,5-4,5 bar | 11 |
| K11 | 7.6 | Output PID minimum 70% | 11 |
| K12, K13 | 10 | `DB_Sim` ditambah sinyal panel, level mengikuti `ForceLevel` | 16 |
| K14 | 9 | Batas sinyal rusak -691 dan 32511 | 10 |
| K15 | - | Daftar data retain | 15 |
| K16 | 9 | Alarm A20-A23 | 9, 13 |
| K17 | 12 | Uji T19 dan seterusnya | FAT |
| K18 | 10 | Nilai mentah dibatasi ke rentang INT | 16 |
| K21 | - | Pompa tanpa aliran ditulis sebagai batasan | 17 |

## 19. Keputusan tambahan U1-U34

Hal berikut tidak ada di brief maupun K1-K22. U1-U8 ditetapkan pada Tahap 1 dan U9-U15 pada Tahap 3. Keduanya disetujui Samuel pada 25 Desember 2026. U16-U21 ditetapkan pada Tahap 4 dan disetujui Samuel pada tanggal yang sama. U22-U27 ditetapkan pada Tahap 5 dan disetujui Samuel pada 25 Desember 2026. U28-U33 (HMI, Tahap 6) disetujui Samuel pada tanggal yang sama, rinciannya di [05_HMI_Spec.md](05_HMI_Spec.md) bagian 10. U34 berasal dari temuan FAT dan disetujui Samuel pada 28 Desember 2026.

| ID | Keputusan | Alasan |
| --- | --- | --- |
| U1 | Tambah sinyal `VfdCommOkA/B` di `DB_IO` | Alarm komunikasi (K16) butuh sumber sinyal |
| U2 | Tambah `BreakFT101`, `StuckSpeedB`, dan `VfdCommOkA/B` di `DB_Sim` | Tanpa ini, A11, A07, A22, dan A23 tidak bisa diuji |
| U3 | `LocalStop` juga menghentikan pompa Manual | Tombol fisik harus menghentikan semuanya |
| U4 | Pompa selalu berhenti saat mode dipindah | Mencegah pompa jalan tanpa disadari operator |
| U5 | Input analog menahan nilai valid terakhir saat sinyal rusak | Mencegah alarm palsu dari penyebab yang sama |
| U6 | Alarm pompa ditahan saat Out of Service | Perawatan tidak memunculkan alarm |
| U7 | Jam operasi terpisah: total dan sejak servis | A19 perlu bisa dinolkan tanpa menghapus jam total |
| U8 | Pompa lama berhenti saat selisih kecepatan pompa baru <= 5% | K8 belum menetapkan angkanya. Pada cek cepat, tekanan selama changeover tetap 3,98-4,07 bar untuk pemakaian 10 dan 20 m³/h [S] |
| U9 | Delay alarm proses (A12-A17) dihitung di `FB_Alarms`. `FB_AnalogIn` hanya memberi status batas dan delay 1 s untuk `Bad` | A14 dan A15 baru boleh dihitung setelah syarat aktifnya terpenuhi. Syarat itu tidak diketahui `FB_AnalogIn` |
| U10 | Fault pompa di-latch di `FB_PumpVFD`. `FB_Alarms` menampilkannya tanpa latch kedua | Dua latch untuk satu fault bisa berbeda status |
| U11 | Fault VFD juga dihapus selama pulsa acknowledge, bukan hanya pada saat Reset ditekan | VFD baru menghapus fault-nya sesaat setelah pulsa. Tanpa ini, operator harus menekan Reset dua kali |
| U12 | `Available` memakai `FltComm` (setelah 1 s), bukan `VfdCommOk` langsung | Gangguan komunikasi sesaat tidak memicu takeover tanpa alarm |
| U13 | Mode selain 1 dan 2 dianggap Out of Service | Nilai mode yang salah tidak boleh menjalankan pompa |
| U14 | Parameter baru: `BadTime` 1 s, `PressLLReset` 2,1 bar, dan rentang `PressRange`, `LevelRange`, `FlowRange` | Nilainya sudah ada di FDS, tetapi belum punya tag |
| U15 | Nilai awal `ManSpeedA/B` = 88% [A] dan `ModeA/B` = 1 [A] | 88% adalah kecepatan kerja sekitar 4 bar. Mode Auto sesuai kondisi awal FAT |
| U16 | Di OB1, `FB_Alarms` dipanggil **sebelum** `FB_Station` | Interlock dan Reset berlaku pada siklus yang sama. Dengan urutan sebaliknya, satu Reset hanya menghapus alarm, dan stasiun tetap di FAULT |
| U17 | Takeover terjadi jika duty tidak tersedia **dan** standby tersedia. Jika keduanya tidak tersedia, A08 langsung membawa stasiun ke FAULT | Tidak perlu masuk TAKEOVER kalau tidak ada pompa pengganti |
| U18 | Satu tag `DutyB` (Bool, retain) menggantikan `DutyLast`. 0 = duty A, 1 = duty B | Duty sekarang dan duty terakhir selalu sama. Dua tag bisa berbeda isi |
| U19 | Status alarm memakai dua UDT berisi 16 Bool, lalu disalin ke `Word1` dan `Word2` dengan `GATHER`. Tanda "sudah dilihat" per alarm diurus HMI. `CmdAck` di PLC hanya mematikan sirine | Menggantikan `UDT_Alarm` per alarm. Rung memakai nama `A01`-`A23`, bukan nomor bit |
| U20 | Latch A08 bisa di-reset begitu stasiun tidak aktif lagi, walaupun pompa masih fault | Fault pompa punya alarm sendiri dan tetap menahan Start. Tanpa ini operator harus menekan Reset dua kali |
| U21 | Delay A12-A18 menjadi parameter di `DB_Param`. Pesan "ditolak" di HMI tampil 5 s [A] | Aturan ladder nomor 6. Lima detik cukup untuk dibaca operator |
| U22 | `PID_Compact` memakai instance DB sendiri, `PID_Pressure`. Bukan multi instance di `FB_PressureCtrl` | Muncul di *Technology objects*, jadi layar *Configuration* dan *Commissioning* langsung bisa dibuka online. Pada multi instance, layar commissioning hanya bisa dibuka lewat instance DB [M4, hal. 52] |
| U23 | Mode PID diminta dengan membandingkan `Active` dan `PidState`, bukan dengan tepi `Active` | Jika PID berhenti sendiri saat stasiun jalan, permintaan diulang sampai berhasil. Tuning (state 1 dan 2) tidak terganggu, karena permintaan automatic hanya muncul pada state 0 |
| U24 | `AutoSpeed` = output PID yang dibatasi lagi dengan batas milik PID (70-100%). Nilai awalnya 70%, bukan 88% | Saat inactive, output PID 0,0. Pompa Auto tidak boleh menerima 0%, walaupun hanya sesaat. Batasnya dibaca dari `PID_Pressure.Config`, jadi angka 70 dan 100 hanya ada di satu tempat |
| U25 | `PressSp` ada di `DB_Hmi`, retain, nilai awal 4,0 bar. PLC menulis balik nilai yang sudah dibatasi. `PressSpDefault` dihapus dari `DB_Param` | Operator langsung melihat nilai yang benar-benar dipakai. Nilai awal cukup ditulis di DB |
| U26 | Waktu siklus PID diisi tetap 0,1 s. Pengukuran dan pengawasan otomatisnya dimatikan [A] | Siemens menyarankan ini untuk PLCSIM, karena siklus OB30 di simulasi bisa berubah-ubah [M4, hal. 104]. Pada CPU nyata, keduanya harus dinyalakan lagi |
| U27 | Parameter PID memakai hasil *Fine tuning* di PLCSIM: Kp 68,64, Ti 4,81 s, bobot P 0,8. | T02-T05 memenuhi kriteria dan tekanan lebih cepat stabil. Hanya berlaku untuk model. Di pompa nyata mulai lagi dari Kp 10, karena noise ikut diperkuat |
| U34 | Perintah HMI dibaca satu kali di awal OB1 dan disalin ke `DB_Cmd`. Bit HMI dihapus hanya jika salinannya 1 | HMI bisa menulis bit di tengah siklus. Sebelumnya 2 dari 61 tekanan Start terhapus sebelum terbaca |

## 20. Rujukan

| Kode | Dokumen | Dipakai untuk |
| --- | --- | --- |
| M1 | [SINAMICS G120X Speed Control via SIMATIC in TIA Portal](https://support.industry.siemens.com/cs/ww/en/view/109772227), Entry-ID 109772227, V1.0, 10/2019 | Telegram 1, bit STW1 dan ZSW1 (hal. 8-10) |
| M2 | [Data sheet SINAMICS G120X 6SL3230-3YE22-1AF0](https://docs.rs-online.com/c5b3/A700000015209199.pdf), Siemens, salinan di RS Components | Rating 5,5 kW (hal. 1) |
| M3 | [AI 8xU/I/RTD/TC ST Equipment Manual](https://support.industry.siemens.com/cs/ww/en/view/59193205), A5E03484864-AF | Nilai analog 4-20 mA (hal. 72, tabel C-8), batas kabel putus (hal. 30) |
| M4 | [SIMATIC PID control Function Manual](https://support.industry.siemens.com/cs/ww/en/view/108210036), A5E35300227-AJ, 11/2025 | `PID_Compact` (hal. 52, 86, 93, 104, 267, 271, 274, 282) |

Dokumen M1 hanya memuat bit yang dipakai blok `SINA_SPEED`. Operating Instructions G120X yang lengkap belum dibaca, jadi ZSW1 bit 0, 1, dan 7 masih belum diverifikasi.
