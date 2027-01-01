# Model plant: compile dan uji di TIA Portal

Panduan memasukkan `FB_PlantModel` ke project utama dan memeriksanya dengan watch table. Perilaku model dijelaskan di [FDS bagian 16](../../docs/01_FDS.md).

**Status di TIA: LULUS**, 25 Desember 2026. Hasilnya di bagian D. Yang diuji hanya model plant, bukan program kontrol. Hasil FAT T01-T34 ada di [06_FAT_Test_Plan.md](../../docs/06_FAT_Test_Plan.md).

| File | Isi |
| --- | --- |
| `01_DB_IO_Sim.scl` | `DB_IO` dan `DB_Sim` |
| `02_FB_PlantModel.scl` | `FB_PlantModel` |
| `03_Data_Pompa_Analog.scl` | UDT dan DB untuk Tahap 3, ditambah di Tahap 4 dan 5, tanpa logika. Versi Tahap 4 di-compile di TIA pada 25 Desember 2026: 0 error, 0 warning. Versi Tahap 5 di-import dan di-compile pada hari yang sama: 0 error, 0 warning. Panduan: [07_Ladder_Guide.md](../../docs/07_Ladder_Guide.md) bagian 2, 8, dan 15 |
| `04_Data_Alarm.scl` | UDT dan DB alarm untuk Tahap 4, tanpa logika. Di-compile di TIA pada 25 Desember 2026: 0 error, 0 warning |
| `05_Data_Perintah.scl` | `DB_Cmd`, salinan perintah HMI, tanpa logika. Dibuat dan di-compile di TIA pada 28 Desember 2026: 0 error, 0 warning. Panduan: [07_Ladder_Guide.md](../../docs/07_Ladder_Guide.md) bagian 18 |

## A. Compile

- [x] 1. Buat project baru `BoosterPump` di folder `tia/`, CPU 1511-1 PN firmware V4.0. Ikuti G0-1 bagian A di [00_G0_Checklist.md](../../docs/00_G0_Checklist.md), termasuk *Support simulation during block compilation*. Jangan pakai `BoosterPump_G0`, project itu hanya untuk uji gerbang.
- [x] 2. *External source files* → *Add new external file* → pilih kedua file `.scl`.
- [x] 3. Klik kanan `01_DB_IO_Sim.scl` → *Generate blocks from source*. Setelah itu baru `02_FB_PlantModel.scl`. Urutannya penting, karena FB memakai kedua DB.
- [x] 4. *Add new block* → *Organization block* → *Cyclic interrupt*, bahasa **LAD**, *Cyclic time* 100 ms (100000 µs). Ini `OB30`.
- [x] 5. Buka OB30, tarik `FB_PlantModel` ke network 1. Nama blok OB: `Cyclic100ms`. Nama instance: `DB_PlantModel`. Judul network: "Model plant (hanya simulasi)".
- [x] 6. Compile *Software (rebuild all)*. Target: 0 error. Catat semua warning.

Langkah 2 dan 3 juga bisa lewat skrip `plc/tools/Import-Scl.ps1 -ProjectName BoosterPump`. Skrip meminta izin Openness di TIA, menimpa blok bernama sama, lalu compile software.

Jika ada error, kirim isi tab *Compile* (nomor baris dan pesannya). Jangan memperbaiki kode di TIA saja, karena file di repo akan berbeda.

## B. Uji lewat watch table

Belum ada blok kontrol, jadi STW1 dan NSOLL_A diisi langsung. Buat watch table `WT_Plant` berisi semua tag di tabel ini, lalu download dan jalankan CPU.

Tampilkan `STW1_A` dan `ZSW1_A` dalam format **Hex**. Toleransi angka: ± 1%.

| No | Yang diubah | Yang diharapkan |
| --- | --- | --- |
| 1 | Tidak ada, setelah download | `PT101_Raw` = 0, `LT101_Raw` = 18432, `ZSW1_A` = `16#0001` |
| 2 | `NSOLL_A` = 14418, `STW1_A` = `16#047E`, lalu `16#047F` | `ZSW1_A` = `16#0007`. `NIST_A` naik ke 14418 dalam sekitar 4,5 s |
| 3 | Tunggu 2 menit | `ActPress` = 4,32 bar, `PT101_Raw` = 11950, `ActFlow` = 10,39 m³/h |
| 4 | `FaultVfdA` = 1, lalu 0 | `ZSW1_A` = `16#0048` dan tetap begitu. `NIST_A` turun ke 0, tekanan turun |
| 5 | `STW1_A` = `16#047E`, lalu `16#04FE`, lalu `16#047E` | `ZSW1_A` = `16#0001` |
| 6 | `BreakPT101` = 1, lalu 0 | `PT101_Raw` = -32768, lalu kembali normal |
| 7 | `BreakerOkB` di `DB_Sim` = 0, lalu 1 | `BreakerOkB` dan `VfdCommOkB` di `DB_IO` = 0, `ZSW1_B` = 0, lalu pulih |
| 8 | `Demand` = 0, `NSOLL_A` = 16384, `STW1_A` = `16#047F`. Tunggu 2 menit | `ActPress` = 6,00 bar, `ActFlow` = 0 |
| 9 | Ulangi langkah 2 untuk B dengan `Demand` = 10 | Sama seperti A |

- [x] 7. Cek waktu siklus: *Online & diagnostics* → *Cycle time*. Catat nilai terpanjangnya. PLCSIM bukan CPU asli, jadi angka ini hanya gambaran.
- [x] 8. Simpan screenshot langkah 3 sebagai `docs/img/tahap2/plant_88persen.png`.


## C. Simulasi di PC

Butuh Python 3 saja, tanpa paket tambahan. Jalankan dari folder proyek:

```powershell
python sim/run_scenarios.py
```

```powershell
python sim/test_plant_model.py
```

| File | Isi |
| --- | --- |
| `sim/plant.py` | Model acuan Python, dan pembungkus untuk menjalankan file SCL yang asli |
| `sim/run_scenarios.py` | Skenario tekanan pada kedua model, dibandingkan dengan tabel brief dan kriteria FAT |
| `sim/test_plant_model.py` | 39 uji perilaku VFD, sensor, dan sinyal panel |
| `sim/scl_interpreter.py` | Interpreter SCL sederhana, disalin dari proyek batch lalu ditambah beberapa fungsi |

Jalankan lagi kedua skrip setiap kali `.scl` berubah.

## D. Hasil uji di TIA

Dijalankan 25 Desember 2026 di TIA Portal V20 dan S7-PLCSIM V20. Project `BoosterPump`, CPU 6ES7 511-1AL03-0AB0 firmware V4.0. Angka dibaca dari `WT_Plant`.

**Compile:** *Software (rebuild all)* 0 error, 0 warning. *Hardware and software* 0 error, 1 warning: display CPU tanpa password, sama seperti di G0.

| No | Uji | Hasil terbaca | Status |
| --- | --- | --- | --- |
| 1 | Kondisi awal | `PT101_Raw` 0, `LT101_Raw` 18432, `ZSW1_A` `16#0001` | Cocok |
| 2 | Start A 88% | `ZSW1_A` `16#0007`, `NIST_A` 14418. Pada satu pembacaan `PT101_Raw` 1619, sama dengan simulasi pada detik ke-5 | Cocok |
| 3 | Kondisi stabil | 4,322 bar, `PT101_Raw` 11950, 10,39 m³/h ([bukti](../../docs/img/tahap2/plant_88persen.png)) | Cocok |
| 4 | Fault VFD A | `16#0048`, tetap setelah `FaultVfdA` = 0. `NIST_A` turun ke 0 | Cocok |
| 5 | Acknowledge | Setelah `16#04FE`, `ZSW1_A` `16#0001` | Cocok |
| 6 | PT-101 putus | -32768, lalu kembali normal | Cocok |
| 7 | Breaker B terbuka | `BreakerOkB` dan `VfdCommOkB` 0, `ZSW1_B` 0, lalu pulih | Cocok |
| 8 | 100% tanpa pemakaian | 6,0 bar, `PT101_Raw` 16589, flow 0 | Cocok |
| 9 | Start B 88% | 4,322 bar, `PT101_Raw` 11951, 10,40 m³/h | Cocok |

**Waktu siklus** (PLCSIM, bukan CPU asli): terpendek 1,004 ms, terakhir 1,012 ms, terpanjang 6,575 ms. Buffer diagnostik tidak mencatat error sejak CPU RUN.

**Yang tidak diuji di TIA:** `NoStart`, `StuckSpeed`, `VfdCommOk` lewat `DB_Sim`, `FaultVfdB`, serta sensor LT-101 dan FT-101 putus. Semuanya baru diuji di PC dengan `sim/test_plant_model.py`, dan akan dipakai lagi di FAT.

**Pengaturan keamanan project:** password data rahasia PLC dan proteksi akses PLC dimatikan atas izin Samuel, hanya untuk simulasi. *Only allow secure PG/PC and HMI communication* tetap aktif. Atur ulang sebelum project dipakai di PLC asli.
