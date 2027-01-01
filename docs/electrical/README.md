# Diagram elektrikal · Booster Pump Station

**Hasil:** [Diagram_Elektrikal.pdf](Diagram_Elektrikal.pdf) (11 lembar A3) dan [dxf/](dxf/) (satu DXF per lembar).
**Status:** desain portofolio, revisi 0, 28 Desember 2026. Proyek portofolio Samuel. Gambar belum diperiksa. **Bukan untuk konstruksi.**

| Lembar | Isi |
| --- | --- |
| 1 | Daftar lembar, dasar desain, sumber |
| 2 | Single line |
| 3, 4 | Diagram daya P-101A dan P-101B |
| 5 | Catu daya 24 VDC dan PROFINET |
| 6 | Input digital |
| 7 | E-stop, safety relay, dan STO |
| 8 | Output digital |
| 9 | Input analog 4-20 mA dengan shield |
| 10 | Daftar terminal |
| 11 | Daftar kabel dan perhitungan |

> **E-stop:** di simulasi, E-stop hanya sinyal ke PLC standar. Itu bukan fungsi keselamatan. Pada panel nyata, E-stop harus memutus daya atau STO lewat safety relay atau F-CPU. Lembar 7 menunjukkan caranya, tetapi tingkat keselamatannya (PL/SIL) belum dihitung.

## 1. Cara gambar dibuat

Brief meminta AutoCAD Electrical dengan file PDF dan DWG. AutoCAD tidak terpasang di laptop ini, jadi gambar dibuat dengan script [gambar.py](gambar.py), yang menghasilkan PDF dan DXF. DXF dibuat dalam format AutoCAD R12, tetapi **belum dibuka di AutoCAD**. Untuk mendapat DWG: buka DXF di AutoCAD, lalu *Save As* → DWG.

```powershell
python docs/electrical/gambar.py
```

Script membaca alamat I/O dari [02_IO_List.csv](../02_IO_List.csv) dan berhenti jika ada I/O yang belum tergambar, atau jika ukuran kabel dan MCCB tidak memenuhi syarat di bagian 3. PDF membutuhkan LaTeX (`lualatex`).

## 2. Data dasar

| Data | Nilai | Sumber |
| --- | --- | --- |
| Sumber | 3 fasa, N, PE, 380/220 V, 50 Hz | [A], dari brief |
| Motor acuan | Siemens 1LE1001-1CB03-4AA4: 5,5 kW, 400 V delta, **11,3 A**, cos phi 0,80, 1465 rpm | [E1] |
| Input VFD | 12,0 A pada 400 V (LO) | [M2, hal. 1] |
| Output VFD | 13,2 A (LO) | [M2, hal. 1] |
| Terminal daya VFD | 1,5-6 mm², torsi 1,3 Nm | [M2, hal. 2], [E3, hal. 1] |
| Pengaman VFD | MCCB 3VA1132, maksimum 32 A, 5 kA. Tipe yang sama dengan arus lebih kecil boleh dipakai | [E2, hal. 2 dan 10] |
| Pengganti jika hubung singkat > 5 kA | Fuse 3NA3812, 32 A, 100 kA | [E2, hal. 4] |
| Suhu | 40 °C di luar panel, 45 °C di dalam panel | [A] |
| Panjang kabel | Feeder 20 m, motor 30 m | [A] |

## 3. Perhitungan

Syarat yang dipakai: `arus beban <= arus MCCB <= Iz`, dengan `Iz = I0 x k1 x k2` [E4, hal. 31].

- `I0` = kemampuan hantar arus kabel tembaga PVC, 3 konduktor berbeban [E4, hal. 38-39, tabel 8].
- `k1` = koreksi suhu PVC: 0,87 pada 40 °C dan 0,79 pada 45 °C [E4, hal. 31, tabel 4].
- `k2` = koreksi 2 rangkaian berdekatan: 0,80 [E4, hal. 34, tabel 5].

| Pemeriksaan | Hitungan | Hasil |
| --- | --- | --- |
| Arus VFD pada 380 V | 12,0 x 400 / 380 | 12,6 A |
| Arus motor pada 380 V | 11,3 x 400 / 380 | 11,9 A, di bawah output VFD 13,2 A |
| Kabel panel 4 mm², metode B1 | 28 x 0,79 x 0,80 | Iz = 17,7 A |
| Kabel motor 4 mm², metode C | 32 x 0,87 x 0,80 | Iz = 22,3 A |
| MCCB pompa | 12,6 <= **16** <= 17,7 A | Cukup |
| Beban total | 2 x 12,6 + 1,3 [A] untuk catu daya 24 V | 26,6 A |
| Feeder 10 mm², metode C | 57 x 0,87 | Iz = 49,6 A |
| MCCB utama | 26,6 <= **40** <= 49,6 A | Cukup |
| Drop tegangan feeder | 3,60 x 26,6 x 0,020 [E4, hal. 59] | 1,9 V |
| Drop tegangan kabel motor | 8,93 x 11,9 x 0,030 [E4, hal. 59] | 3,2 V |
| Drop total | 5,1 / 380 | 1,3%, di bawah anjuran 4% [E4, hal. 56] |

Kabel 4 mm² juga masih di atas 125% arus VFD (15,8 A). Aturan 125% untuk sirkit motor disebut berasal dari PUIL, tetapi hanya terbaca lewat kutipan pihak lain. Pasalnya **belum diverifikasi**.

Motor dan VFD dihitung untuk dua pompa jalan bersamaan, karena itu terjadi saat changeover dan bisa terjadi di mode Manual.

## 4. Keputusan desain

| Keputusan | Alasan |
| --- | --- |
| Semua perangkat PROFINET ke satu switch, tidak berantai | Jika berantai, membuka Q-101A mematikan port VFD-101A. VFD-101B ikut putus dan takeover gagal |
| E-stop memakai tiga kontak NC | Dua kanal untuk safety relay, satu untuk sinyal PLC |
| Kontak bantu safety relay seri dengan `EStopOk` [A] | PLC tahu jika safety relay belum di-reset |
| Transmitter 2 kawat, dicatu modul AI [A] | Tidak perlu catu daya terpisah |
| Shield analog ditanahkan di sisi panel [A] | Menghindari arus pentanahan melingkar |
| Shield kabel motor di kedua ujung [A] | Umum untuk mengurangi gangguan VFD. Cek Operating Instructions G120X |

## 5. Belum diverifikasi

| Hal | Yang harus dilakukan |
| --- | --- |
| Arus hubung singkat di titik sambung | Minta data ke pemilik jaringan. Jika di atas 5 kA, ganti MCCB dengan fuse |
| Nomor artikel MCCB 16 A dan 40 A, serta selektivitasnya | Pilih dari katalog 3VA |
| Pengaman feeder di sisi sumber | Di luar lingkup gambar ini |
| Luas PE untuk arus bocor VFD | Cek Operating Instructions G120X |
| DIP switch dan parameter STO | Cek Operating Instructions G120X |
| Jenis safety relay, catu daya, switch, lampu, dan sirine | Pilih, lalu isi nomor terminalnya |
| Beban 24 VDC | Jumlahkan dari lembar data semua perangkat |
| Pasal PUIL 2011 | Naskah di situs ESDM tidak bisa dibuka pada 28 Desember 2026. Tabel IEC 60364-5-52 dipakai lewat [E4] |

## 6. Sumber

| Kode | Dokumen |
| --- | --- |
| M2, M3 | Lihat [FDS bagian 20](../01_FDS.md) |
| E1 | [Data sheet motor 1LE1001-1CB03-4AA4](https://static.datasheets.com/doc/12571950-siemens-1le1001-1cb03-4aa4-ds.pdf), Siemens, salinan di datasheets.com |
| E2 | [Protective Devices for SINAMICS G120X](https://cache.industry.siemens.com/dl/files/895/109762895/att_1026637/v1/G120X_protective_device_prod_info_0720.pdf), 07/2020, A5E46274639A AG |
| E3 | [SINAMICS G120X Compact Installation Instructions](https://cache.industry.siemens.com/dl/files/856/109808856/att_1100157/v1/G120X_cmpct_inst_instr_0222_en-US.pdf), 02/2022, A5E45631727A-AK |
| E4 | [ABB Electrical Installation Handbook Vol. 2](https://library.e.abb.com/public/561a28a17753c444c125714f00360967/1SDC010001D0204.pdf), edisi 4, 1SDC010001D0204 |
| E5 | [DI 16x24VDC HF Manual](https://cache.industry.siemens.com/dl/files/001/59193001/att_842420/v1/s71500_di_16x24vdc_hf_manual_en-US_en-US.pdf), 04/2015, A5E03485952-AE |
| E6 | [DQ 16x24VDC/0.5A HF Manual](https://cache.industry.siemens.com/dl/files/717/109480717/att_861355/v1/s71500_dq_16x24vdc_0_5a_hf_manual_en-US_en-US.pdf), 11/2015, A5E35683409-AA |
