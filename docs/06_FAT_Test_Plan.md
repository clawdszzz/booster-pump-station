# 06 · Rencana uji FAT (simulasi)

FAT (*Factory Acceptance Test*) membuktikan bahwa sistem bekerja sesuai [FDS](01_FDS.md) sebelum dikirim ke lokasi. Uji ini dijalankan di S7-PLCSIM V20 dan simulasi KTP900 Basic.

**Status: T01-T34 LULUS**, dijalankan di PLCSIM pada 28 Desember 2026. Hasil disetujui Samuel pada tanggal yang sama. Satu temuan, yaitu sebagian tekanan tombol HMI hilang, sudah diperbaiki pada hari yang sama (bagian 7). Dua puluh uji diulang pada program baru dan lulus (bagian 8). Hasil simulasi Python tidak dihitung sebagai hasil uji.

## 1. Aturan

- Isi *Status* dengan LULUS atau GAGAL, dan *Bukti* dengan gambar di `docs/img/fat/` (`Txx_*`) dan nama rekaman di `docs/data/fat/`.
- Uji yang gagal tetap dicatat bersama penyebab dan perbaikannya. Jangan dihapus.
- Waktu nyata, tanpa percepatan.
- Kriteria tekanan berasal dari simulasi di brief ditambah margin [S]. Simulasi Tahap 2 dengan output PID minimum 70% memenuhi semua kriteria itu, jadi kriterianya tidak diubah. Lihat bagian 4.

**Kondisi awal standar**, dipakai kecuali disebut lain:

| Item | Nilai |
| --- | --- |
| `DB_Sim` | Semua nilai awal sesuai FDS bagian 16. `Demand` = 10, `ForceLevel` = 2,0 |
| Mode pompa | A dan B Auto |
| Setpoint | 4,0 bar |
| Alarm | Sudah di-reset, tidak ada yang aktif |
| Stasiun | STOPPED |

Uji level memakai 0,25 m, bukan tepat 0,3 m, karena pembulatan nilai mentah bisa membuat 0,3 m terbaca sedikit di atas batas.

Kolom *Tahap* menunjukkan kapan uji pertama kali bisa dijalankan. Semua uji diulang lengkap di Tahap 6.

## 2. Uji utama

| ID | Uji | Langkah | Kriteria lulus | Tahap | Status | Bukti |
| --- | --- | --- | --- | --- | --- | --- |
| T01 | Kondisi awal | Download, CPU RUN, tunggu 10 s | STOPPED, semua output mati, tidak ada alarm | 4 | LULUS | [kondisi_awal](img/fat/T01_kondisi_awal.jpg) |
| T02 | Start normal | `Demand` = 12, tekan Start. Setelah stabil, tekan Stop | Masuk 4,0 ± 0,1 bar dalam 70 s, puncak < 4,7 bar. Stop: kembali ke STOPPED | 5 | LULUS | `R1`, [running](img/fat/T02_running.jpg), [stop](img/fat/T02_stop.jpg) |
| T03 | Pemakaian naik | RUNNING stabil, `Demand` 10 -> 20 | Minimum >= 3,6 bar, kembali ± 0,1 bar dalam 35 s | 5 | LULUS | `R1`, [overview](img/fat/T03_overview.jpg) |
| T04 | Pemakaian turun | RUNNING stabil, `Demand` 20 -> 10 | Maksimum <= 4,4 bar, kembali ± 0,1 bar dalam 35 s | 5 | LULUS | `R1`, [overview](img/fat/T04_overview.jpg) |
| T05 | VFD duty fault | `Demand` = 15, A sebagai duty, `FaultVfdA` = 1 | A02, B mengambil alih, minimum >= 3,2 bar, kembali ± 0,1 bar dalam 45 s | 4, tekanan di 5 | LULUS | `R1`, [takeover](img/fat/T05_takeover.jpg) |
| T06 | Duty gagal start | a) `NoStartA` = 1, giliran A, Start. b) Ulangi dengan `NoStartB`, giliran B | A04 (lalu A05) setelah 3 s, pompa lain jalan, state 20 | 4 | LULUS | `R3`, [a_alarm](img/fat/T06a_alarm.jpg), [b_alarm](img/fat/T06b_alarm.jpg) |
| T07 | Deviasi kecepatan | a) A duty, stabil di `Demand` = 10, `StuckSpeedA` = 1, lalu `Demand` = 20. b) Ulangi untuk B | A06 (lalu A07) muncul 8 s sejak selisih melewati 10%, pompa lain jalan | 5 | LULUS | `R2`, [a_alarm](img/fat/T07a_alarm.jpg), [b_alarm](img/fat/T07b_alarm.jpg) |
| T08 | Kedua pompa gagal | RUNNING, `FaultVfdA` = 1, lalu `FaultVfdB` = 1 | A02, A03, dan A08. State FAULT, kedua STW1 = `16#047E` | 4 | LULUS | `R1`, [alarm](img/fat/T08_alarm.jpg), [overview](img/fat/T08_overview.jpg) |
| T09 | Rotasi | Tiga kali Start dan Stop dari kondisi `DutyB` = 1 | Duty berurutan A, B, A | 4 | LULUS | `R1`, [start1](img/fat/T09_start1.jpg), [start2](img/fat/T09_start2.jpg), [start3](img/fat/T09_start3.jpg) |
| T10 | Changeover | RUNNING, tekan Changeover | Duty bertukar, pompa lama berhenti setelah selisih kecepatan <= 5%, tidak muncul A14 | 4, tekanan di 5 | LULUS | `R1`, [selama](img/fat/T10_selama.jpg), [setelah](img/fat/T10_setelah.jpg) |
| T11 | Level sangat rendah | RUNNING, `ForceLevel` = 0,25. Lalu 0,5 dan tekan Start. Lalu 0,7 dan tekan Start | Pompa berhenti, STOPPED, A16. Start ditolak pada 0,5 m, diterima pada 0,7 m | 4 | LULUS | `R2`, [alarm](img/fat/T11_alarm.jpg), [diterima](img/fat/T11_diterima.jpg), [ditolak](img/fat/T11_ditolak.jpg), [level_025](img/fat/T11_level_025.jpg) |
| T12 | Tekanan sangat tinggi | Stasiun STOPPED, A Manual 100%, `Demand` = 0, start A. Setelah trip, `Demand` = 10 lalu Reset | A12 pada 5,5 bar, pompa berhenti, FAULT. Reset berhasil setelah tekanan turun | 5 | LULUS | `R4`, [alarm](img/fat/T12_alarm.jpg), [pompa](img/fat/T12_pompa.jpg), [reset](img/fat/T12_reset.jpg) |
| T13 | Pipa bocor | RUNNING stabil, `Demand` = 60 | Tekanan < 2,0 bar. A14 muncul, lalu A15 setelah 10 s di bawah 2,0 bar, FAULT. A11 boleh muncul sebentar | 4 | LULUS | `R4`, [alarm](img/fat/T13_alarm.jpg), [overview](img/fat/T13_overview.jpg) |
| T14 | PT-101 putus | RUNNING, `BreakPT101` = 1 | A09 setelah 1 s, pompa berhenti, FAULT. A15 dan A12 tidak muncul | 4 | LULUS | `R3`, [alarm](img/fat/T14_alarm.jpg), [overview](img/fat/T14_overview.jpg) |
| T15 | E-stop | RUNNING, `EStopOk` = 0, lalu 1 | A01, semua perintah mati. Tidak start sendiri setelah `EStopOk` = 1 | 4 | LULUS | `R3`, [estop](img/fat/T15_estop.jpg), [pulih](img/fat/T15_pulih.jpg) |
| T16 | Interlock di Manual | A Manual dan jalan, `ForceLevel` = 0,25, tekan start manual. Lalu `ForceLevel` = 2,0 | A16, A berhenti, start manual ditolak. A tidak jalan sendiri setelah level pulih | 4 | LULUS | `R3`, [interlock](img/fat/T16_interlock.jpg), [level_pulih](img/fat/T16_level_pulih.jpg) |
| T17 | Reset saat penyebab ada | `EStopOk` = 0, tekan Reset. Lalu `EStopOk` = 1, tekan Reset | Reset pertama: A01 tetap. Reset kedua: A01 hilang, STOPPED | 4 | LULUS | `R3`, [reset1](img/fat/T17_reset1.jpg), [reset2](img/fat/T17_reset2.jpg) |
| T18 | CPU restart | RUNNING, CPU STOP lalu RUN | STOPPED, tidak ada pompa start sendiri, `PidState` = 0 | 4, PID di 5 | LULUS | [cpu_stop](img/fat/T18_cpu_stop.jpg), [pid](img/fat/T18_pid.jpg), [setelah_run](img/fat/T18_setelah_run.jpg) |

## 3. Uji tambahan

Ditambahkan sesuai keputusan K17, ditambah uji untuk K2, K6, K10, K11, K15, dan U3.

| ID | Uji | Langkah | Kriteria lulus | Tahap | Status | Bukti |
| --- | --- | --- | --- | --- | --- | --- |
| T19 | FT-101 putus | RUNNING, `BreakFT101` = 1, lalu 0 | A11 setelah 1 s, stasiun tetap RUNNING. A11 hilang sendiri | 4 | LULUS | `R2`, [alarm](img/fat/T19_alarm.jpg), [overview](img/fat/T19_overview.jpg) |
| T20 | Tekanan tinggi | Stasiun STOPPED, A Manual 93%, `Demand` = 0, start A | Tekanan berhenti di antara 5,0 dan 5,5 bar. A13 setelah 2 s, A12 tidak muncul | 5 | LULUS | `R4`, [alarm](img/fat/T20_alarm.jpg), [overview](img/fat/T20_overview.jpg) |
| T21 | Level rendah | RUNNING, `ForceLevel` = 0,7, lalu 2,0 | A17 setelah 5 s, stasiun tetap RUNNING. A17 hilang sendiri | 4 | LULUS | `R2`, [alarm](img/fat/T21_alarm.jpg), [overview](img/fat/T21_overview.jpg) |
| T22 | Standby fault | RUNNING dengan A duty, `FaultVfdB` = 1 | A03 dan A18. State tetap 20, A tidak terganggu | 4 | LULUS | `R1`, [alarm](img/fat/T22_alarm.jpg), [overview](img/fat/T22_overview.jpg) |
| T23 | Batas servis | `ServiceHours` diubah ke 0, lalu dikembalikan ke 2000. Uji `ServiceResetA` setelah A pernah jalan | A19 muncul lalu hilang. Jam sejak servis A = 0, jam total tidak berubah | 4 | LULUS | `R4`, [alarm](img/fat/T23_alarm.jpg), [sebelum](img/fat/T23_sebelum.jpg), [sesudah](img/fat/T23_sesudah.jpg) |
| T24 | Breaker trip | RUNNING dengan A duty, `BreakerOkA` = 0. Ulangi untuk B | A20 (lalu A21), takeover. A22/A23 tidak muncul | 4 | LULUS | `R2`, [a_alarm](img/fat/T24a_alarm.jpg), [b_alarm](img/fat/T24b_alarm.jpg) |
| T25 | VFD putus komunikasi | RUNNING dengan A duty, `VfdCommOkA` = 0. Ulangi untuk B | A22 (lalu A23) setelah 1 s, takeover. A04/A05 tidak muncul | 4 | LULUS | `R2`, [a_alarm](img/fat/T25a_alarm.jpg), [b_alarm](img/fat/T25b_alarm.jpg) |
| T26 | Out of Service | B ke Out of Service, `BreakerOkB` = 0, Start. Coba Changeover | A menjadi duty. A21 tidak muncul, A18 muncul. Changeover ditolak | 4 | LULUS | `R3`, [alarm](img/fat/T26_alarm.jpg), [ditolak](img/fat/T26_ditolak.jpg) |
| T27 | Duty ke Manual | RUNNING dengan A duty, `ModeA` = 2 | A berhenti, B mengambil alih, state 20, A18 muncul | 4 | LULUS | `R3`, [alarm](img/fat/T27_alarm.jpg), [pompa](img/fat/T27_pompa.jpg) |
| T28 | Changeover ditolak | RUNNING, standby fault, tekan Changeover | State tetap 20, duty tidak berubah, HMI menampilkan alasan | 4, HMI di 6 | LULUS | `R1`, [ditolak](img/fat/T28_ditolak.jpg) |
| T29 | Pompa baru gagal saat changeover | RUNNING dengan A duty, `NoStartB` = 1, tekan Changeover | A05 setelah 3 s. A tetap duty dan tetap jalan, state kembali 20, tidak ke FAULT | 4 | LULUS | `R1`, [alarm](img/fat/T29_alarm.jpg), [overview](img/fat/T29_overview.jpg) |
| T30 | LT-101 putus | RUNNING, `BreakLT101` = 1 | A10 setelah 1 s, FAULT. A16 dan A17 tidak muncul | 4 | LULUS | `R2`, [alarm](img/fat/T30_alarm.jpg), [overview](img/fat/T30_overview.jpg) |
| T31 | Setpoint dan data retain | Masukkan setpoint 5,0 dan 3,0. Isi 4,2, ubah `ModeB` = 3, lalu CPU STOP dan RUN | Dibatasi ke 4,5 dan 3,5. Setelah RUN: setpoint 4,2, `ModeB` = 3, jam operasi dan `DutyB` tetap | 5 | LULUS | [batas_atas](img/fat/T31_batas_atas.jpg), [batas_bawah](img/fat/T31_batas_bawah.jpg), [jam_operasi](img/fat/T31_jam_operasi.jpg), [sebelum_stop](img/fat/T31_sebelum_stop.jpg), [setelah_run](img/fat/T31_setelah_run.jpg) |
| T32 | Sirine dan acknowledge | Picu A01, tekan Ack, lalu picu A09 | Sirine menyala, mati setelah Ack, menyala lagi untuk A09. Alarm tidak hilang oleh Ack | 4 | LULUS | `R3`, [a09](img/fat/T32_a09.jpg), [ack](img/fat/T32_ack.jpg), [sirine](img/fat/T32_sirine.jpg) |
| T33 | Pemakaian dari nol | RUNNING dengan `Demand` = 0 sampai tekanan konstan (sekitar 4,4 bar [S]), lalu 15 | Minimum >= 3,2 bar [A], A14 tidak muncul. Pembanding: 3,50 bar [S] | 5 | LULUS | `R1`, [demand_nol](img/fat/T33_demand_nol.jpg), [setelah](img/fat/T33_setelah.jpg) |
| T34 | Tombol panel | Start dengan `LocalStart`. Jalankan B di Manual, lalu `LocalStop` = 0 | Stasiun start. Setelah `LocalStop` = 0, kedua pompa berhenti dan state STOPPED | 4 | LULUS | `R3`, [jalan](img/fat/T34_jalan.jpg), [stop](img/fat/T34_stop.jpg) |

## 4. Simulasi pembanding [S]

Kp = 10, Ti = 5 s, bejana 40 L/bar, ramp 5 s. Kolom *Brief* memakai output minimum 50%, kolom *Tahap 2* memakai 70% (K11). Semua tabel di bagian ini **bukan** hasil uji.

Setiap sel berisi tekanan min / maks dan waktu kembali ke ± 0,1 bar.

| Skenario | Uji | Brief | Tahap 2: `FB_PlantModel` |
| --- | --- | --- | --- |
| Start, 12 m³/h | T02 | - / 4,35 bar, 49 s | - / 4,35 bar, 50 s |
| 10 -> 20 m³/h | T03 | 3,75 / 4,02 bar, 23 s | 3,76 / 4,02 bar, 23 s |
| 20 -> 10 m³/h | T04 | 4,00 / 4,27 bar, 19 s | 4,00 / 4,27 bar, 20 s |
| Takeover, 15 m³/h, deteksi 1 s | T05 | 3,50 / 4,19 bar, 32 s | 3,53 / 4,18 bar, 32 s |
| Takeover, 20 m³/h, deteksi 2,5 s | - | 3,17 / 4,16 bar, 41 s | 3,22 / 4,16 bar, 40 s |
| Takeover, 15 m³/h, deteksi 0,1 s | T05 | - | 3,62 / 4,14 bar, 29 s |
| 0 -> 15 m³/h | T33 | - | 3,50 / 4,42 bar, 29 s |

Fault VFD (A02) dideteksi tanpa tunda, jadi baris 0,1 s paling dekat dengan T05.

| Hal lain | Uji | Hasil Tahap 2 |
| --- | --- | --- |
| Changeover, 10 dan 20 m³/h | T10 | Tekanan 3,98-4,07 bar, pompa bertukar setelah 4,0-4,5 s |
| Kecepatan tertahan, 10 -> 20 m³/h | T07 | Selisih melewati 10% setelah 11,2 s, jadi A06 muncul sekitar 19 s setelah `Demand` diubah. Tekanan terendah sebelum itu 3,44 bar |
| Manual 100%, `Demand` = 0 | T12 | 5,5 bar tercapai setelah 30 s dari tekanan nol |
| Manual 93%, `Demand` = 0 | T20 | Tekanan berhenti di 5,19 bar |
| Pipa bocor, `Demand` = 60 | T13 | Di bawah 2,0 bar setelah 13 s (kecepatan tetap 88%) atau 17 s (PID), jadi A15 sekitar 10 s setelah itu |

Angka ini dibuat oleh `sim/run_scenarios.py`. Pada Tahap 5 uji yang sama dijalankan dengan seluruh logika stasiun lewat `sim/test_tahap5.py`. Hasilnya berbeda paling banyak 0,1 bar dan 2 s, dan semua kriteria tetap terpenuhi [S].

Sejak 25 Desember 2026 parameter PID di PLC adalah hasil tuning (Kp 68,64, Ti 4,81 s, bobot P 0,8). Pembanding untuk FAT dengan nilai itu, dari `sim/test_tahap5.py` [S]:

| Uji | Tekanan min / maks | Waktu kembali ke ± 0,1 bar |
| --- | --- | --- |
| T02 | - / 4,00 bar | 25 s |
| T03 | 3,92 / 4,00 bar | Tidak keluar pita |
| T04 | 4,00 / 4,09 bar | Tidak keluar pita |
| T05 | 3,62 / 4,04 bar | 8 s |
| T10, 20 m³/h | 3,99 / 4,05 bar | Tidak keluar pita |
| T33, dari start | 3,92 / 4,00 bar | Tidak keluar pita |
| T33, turun dari 10 m³/h | 3,84 / 4,05 bar | 6 s |

Pada T07, selisih kini melewati 10% setelah 2,4 s, jadi A06 muncul sekitar 10 s setelah `Demand` diubah [S].

Jika hasil PLC berbeda jauh dari angka ini, cari sebabnya dulu sebelum mengubah kriteria.

## 5. Kriteria lulus keseluruhan

Versi 1 lulus jika T01-T34 semuanya punya status dan bukti, dan tidak ada uji GAGAL yang belum dijelaskan. Fitur versi 2 baru boleh dikerjakan setelah itu.

## 6. Hasil 28 Desember 2026

Bagian ini berisi hasil sebelum perbaikan perintah HMI. Uji ulang sesudahnya ada di bagian 8.

Sumber perintah adalah tombol di simulator HMI. Gangguan diberikan lewat watch table `WT_FAT`. Rekaman `R1`-`R5` diambil dari *Traces* TIA setiap 100 ms di OB30, jadi ketelitian waktunya sekitar 0,1 s. Setiap rekaman terdiri dari `Rx_proses.csv` dan `Rx_simulasi.csv`, kecuali `R5` yang hanya berisi proses. Urutan peristiwa dicetak dengan `python sim/analyze_fat.py R1`.

T01, T18, dan T31 tidak punya rekaman. Buktinya hanya gambar layar, karena trace berhenti saat CPU STOP.

| ID | Hasil terukur di PLCSIM |
| --- | --- |
| T01 | CPU RUN 02:09:05. State 0, `Word1` = `Word2` = 0, kedua STW1 = `16#047E`, sirine mati |
| T02 | Puncak 4,00 bar, masuk pita setelah 25,4 s. Stop: STOPPED |
| T03 | Minimum 3,92 bar, tidak keluar pita |
| T04 | Maksimum 4,09 bar, tidak keluar pita |
| T05 | A02 setelah 0,1 s. Minimum 3,62 bar, kembali 8,2 s setelah fault |
| T06 | A04 dan A05 masing-masing 3,0 s setelah start, pompa lain jalan, state 20 |
| T07 | A06 dan A07 masing-masing 8,0 s sejak selisih melewati 10%. Tekanan terendah 3,13 bar |
| T08 | A02, A03, A08. State 90, kedua STW1 = `16#047E` |
| T09 | Duty A, B, A |
| T10 | Pompa lama berhenti setelah 4,0 s, saat kecepatan 82,0% dan 84,7%. Tekanan 4,00 bar, tanpa A14 |
| T11 | A16 setelah 1,0 s, STOPPED. Ditolak pada 0,5 m, diterima pada 0,7 m |
| T12 | A12 pada sampel pertama di atas 5,5 bar (5,55 bar), FAULT. Reset berhasil pada 4,67 bar |
| T13 | A14 setelah 10,0 s di bawah 3,0 bar. A15 9,9 s setelah sampel pertama di bawah 2,0 bar, FAULT. A11 sempat muncul 8,9 s |
| T14 | A09 setelah 1,1 s, FAULT. A12 dan A15 tidak muncul |
| T15 | A01 setelah 0,1 s, semua perintah mati. Tetap FAULT setelah `EStopOk` = 1 |
| T16 | A16 setelah 1,0 s, A berhenti, start manual ditolak. A tetap berhenti setelah level pulih |
| T17 | Reset pertama: A01 tetap. Reset kedua: A01 hilang, STOPPED |
| T18 | STOPPED, kedua pompa 0%, `PidState` = 0. Dipantau 25 s setelah RUN |
| T19 | A11 setelah 1,1 s, tetap RUNNING. Hilang sendiri |
| T20 | Tekanan berhenti di 5,19 bar. A13 setelah 2,0 s, tanpa A12 |
| T21 | A17 setelah 5,1 s, tetap RUNNING. Hilang sendiri |
| T22 | A03 setelah 0,1 s, A18 setelah 2,1 s. State 20, A tidak terganggu |
| T23 | A19 muncul lalu hilang. `RunSecService` A 2092 -> 0, `RunSecTotal` tetap 2667 |
| T24 | A20 dan A21 setelah 0,1 s, takeover. A22/A23 tidak muncul |
| T25 | A22 dan A23 setelah 1,1 s, takeover. A04/A05 tidak muncul |
| T26 | A duty, A18 muncul, A21 tidak muncul. Changeover ditolak |
| T27 | A berhenti, B mengambil alih, state 20, A18 |
| T28 | State 20, duty tetap. HMI: "Changeover ditolak. Perlu state RUNNING dan standby siap." |
| T29 | A05 setelah 3,0 s. A tetap duty, state 30 -> 20 |
| T30 | A10 setelah 1,1 s, FAULT. A16 dan A17 tidak muncul |
| T31 | HMI menolak 5,0 dan 3,0. Ditulis langsung ke PLC: menjadi 4,5 dan 3,5. Setelah RUN: 4,2 bar, `ModeB` = 3, `DutyB` = 0 (nilai awal 1), `RunSecService` A tetap 43, total A 2710 |
| T32 | Sirine menyala, mati setelah Ack, menyala lagi untuk A09. A01 tetap ada setelah Ack |
| T33 | Tekanan konstan 4,05 bar, minimum 3,84 bar, kembali setelah 6,5 s. Tanpa A14 |
| T34 | Stasiun start dari `LocalStart`. Setelah `LocalStop` = 0 kedua pompa berhenti, STOPPED |

Tekanan cocok dengan pembanding tuning di bagian 4: selisih terbesar 0,01 bar dan 0,5 s.

**Koreksi pada Tahap 7:** waktu pulih T05 sebelumnya tertulis 6,1 s. Angka itu dihitung dari munculnya A18, bukan dari saat VFD fault. Dari rekaman yang sama, waktu yang benar 8,2 s (batas 45 s). Status T05 tidak berubah. Waktu T02 dan T33 sudah diperiksa ulang dan benar.

## 7. Temuan yang sudah diperbaiki: tekanan tombol HMI kadang hilang

| Hal | Isi |
| --- | --- |
| Gejala | Tombol Start tertekan di HMI, tetapi stasiun tidak start dan pesan "Start ditolak" tidak muncul |
| Saat FAT | Dua kali: sebelum T14 ([gambar](img/fat/Temuan_start1_hilang.jpg)) dan sebelum T06b ([gambar](img/fat/Temuan_start2_hilang.jpg)). Kedua uji diulang dengan menekan Start sekali lagi, lalu lulus |
| Pengukuran | Level 0,5 m, Start ditekan 61 kali. `StartRejected` hanya muncul 59 kali, jadi **2 dari 61 hilang** (sekitar 3%). Rekaman `R5` |
| Penyebab | HMI menulis `CmdStart` di tengah siklus, setelah network 4 `FB_Station` membacanya. Network 22 lalu menghapusnya sebelum sempat dibaca. Tidak diamati langsung per siklus, tetapi cocok dengan hasil perbaikan |
| Dampak | Operator harus menekan lagi. E-stop dan tombol stop panel tidak terpengaruh karena tidak lewat HMI |
| Perbaikan | Disetujui Samuel dan dikerjakan pada 28 Desember 2026. `FC_HmiCmd` di network 1 OB1 menyalin setiap perintah ke `DB_Cmd`, lalu menghapus bit HMI hanya jika salinannya 1. Rincian: [07_Ladder_Guide.md](07_Ladder_Guide.md) bagian 18 |
| Hasil | **200 dari 200 tekanan terbaca**, rekaman `R6` ([gambar](img/fat/Perbaikan_200_tekanan.jpg)). Dengan tingkat kehilangan lama (3%), peluang mendapat hasil ini secara kebetulan sekitar 0,1% |
| Status | **Selesai**, disetujui Samuel pada 28 Desember 2026 |

Pengukuran `R6` memakai cara yang sama dengan `R5`, dengan dua perbedaan: 200 tekanan, bukan 61, dan `MsgTime` diubah sementara dari 5 s ke 0,3 s supaya tekanan bisa berjarak sekitar 1 s. `MsgTime` sudah dikembalikan ke 5 s. Hitung ulang dengan `python sim/count_presses.py R6 200`.

Yang diukur dengan banyak tekanan hanya Start. Sepuluh perintah lain memakai rung dengan bentuk yang sama.

## 8. Uji ulang setelah perbaikan

Perbaikan mengubah OB1, `FB_Alarms`, `FB_DutyStandby`, dan `FB_Station`. Dua puluh uji diulang pada program baru. Pilihannya mencakup **setiap kontak dan pin yang diganti**. Rekaman: `R7` dan `R8`. Semuanya memenuhi kriteria di bagian 2 dan 3.

| ID | Hasil setelah perbaikan | Rekaman |
| --- | --- | --- |
| T02 | Puncak 4,00 bar, masuk pita setelah 25,4 s. Stop: STOPPED | `R7` |
| T05 | A02 setelah 0,1 s. Minimum 3,61 bar, kembali 8,2 s setelah fault | `R8` |
| T08 | A02, A03, A08, state 90. Satu Reset menghapus ketiganya | `R7` |
| T09 | Duty berganti pada setiap start: B, A, B (duty awal A) | `R7` |
| T10 | Pompa lama berhenti setelah 4,0 s. Tekanan 4,00 bar, tanpa A14 | `R7` |
| T11 | A16 setelah 1,1 s, STOPPED. Ditolak pada 0,5 m, diterima pada 0,7 m | `R7` |
| T12 | A12 pada sampel pertama di atas 5,5 bar (5,55 bar), FAULT. Reset berhasil pada 4,96 bar | `R8` |
| T13 | A14 setelah 9,9 s di bawah 3,0 bar. A15 10,0 s setelah sampel pertama di bawah 2,0 bar, FAULT. A11 sempat muncul 8,9 s | `R7` |
| T15 | A01 setelah 0,1 s. Tetap FAULT setelah `EStopOk` = 1 | `R7` |
| T16 | A16, A berhenti, start manual ditolak. A tetap berhenti setelah level pulih | `R8` |
| T17 | Reset pertama: A01 tetap. Reset kedua: A01 hilang, STOPPED | `R7` |
| T18 | STOPPED, kedua pompa 0%. Dipantau 25 s setelah RUN ([gambar](img/fat/Perbaikan_T18_setelah_run.jpg)). `PidState` tidak dibaca ulang | - |
| T22 | A03 setelah 0,1 s, A18 setelah 2,1 s. State 20, A tidak terganggu | `R7` |
| T23 | A19 muncul lalu hilang. `RunSecService` A 200 -> 0, total tetap 2867. `RunSecService` B 16 -> 0 | `R8` |
| T26 | A duty, A18 muncul, A21 tidak muncul. Changeover ditolak | `R8` |
| T28 | Changeover ditolak, state 20, duty tetap, alasan tampil di HMI | `R7` |
| T29 | A05 setelah 3,1 s. A tetap duty, state 30 -> 20 | `R8` |
| T30 | A10 setelah 1,1 s, FAULT. A16 dan A17 tidak muncul | `R7` |
| T32 | Sirine menyala, mati setelah Ack, menyala lagi untuk A09. A01 tetap ada setelah Ack | `R7` |
| T34 | Stasiun start dari `LocalStart`. Setelah `LocalStop` = 0 kedua pompa berhenti, STOPPED | `R8` |

**Tidak diulang:** T01, T03, T04, T06, T07, T14, T19, T20, T21, T24, T25, T27, T31, dan T33. Hasilnya berasal dari program sebelum perbaikan. Jalur logikanya tidak diubah, tetapi itu alasan rancangan, bukan hasil uji.
