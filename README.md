# Booster Pump Station · Duty/Standby + VFD · Siemens TIA Portal V20

> **English summary:** A simulated water booster station with two VFD-driven pumps, controlled by a SIMATIC S7-1500 on S7-PLCSIM V20 and operated from a KTP900 Basic HMI. All control logic is ladder (LAD, 109 networks). Pumps rotate duty on every start, and the standby pump takes over automatically when the duty pump fails. `PID_Compact` holds the header at 4.0 bar through PROFIdrive telegram 1. All 34 factory acceptance tests passed in PLCSIM. The plant is a model and no real hardware was used. Portfolio project by Samuel.

https://github.com/user-attachments/assets/f595972f-a2e3-4e25-b944-fbd29a3da816

**Video demo (2 menit 51 detik):** start normal, perubahan pemakaian, takeover, alarm dan reset, changeover, stop. Jika tidak bisa diputar, [unduh videonya](docs/video/BoosterPump_demo.mp4).

> **Ini simulasi.** PLC berjalan di S7-PLCSIM. Pompa, pipa, dan VFD adalah model matematika. Tidak ada perangkat nyata yang dipakai, jadi tuning PID tidak berlaku langsung untuk pompa nyata.
>
> **E-stop di sini bukan fungsi keselamatan.** E-stop hanya sinyal ke PLC standar. Mesin nyata memerlukan safety relay atau F-CPU yang memutus daya atau STO.

---

## 1. Apa yang dibangun

Stasiun menjaga tekanan header air tetap **4,0 bar** saat pemakaian berubah antara 0 dan 20 m³/h.

![Diagram proses: tangki TK-101, pompa P-101A dan P-101B, header, dan pemakai](docs/img/readme/proses.svg)

| Fitur | Di mana |
| --- | --- |
| Rotasi duty, takeover otomatis, changeover tanpa tekanan turun | `FB_DutyStandby` |
| Satu blok pompa untuk dua pompa: Auto, Manual, Out of Service | `FB_PumpVFD` |
| Kontrol VFD lewat PROFIdrive telegram 1 (STW1, ZSW1) | `FB_PumpVFD` |
| Kontrol tekanan dengan `PID_Compact`, setpoint 3,5-4,5 bar | `FB_PressureCtrl` |
| Input 4-20 mA dengan deteksi kabel putus dan hysteresis | `FB_AnalogIn` |
| 23 alarm dengan latch, acknowledge, dan reset | `FB_Alarms`, [daftar alarm](docs/04_Alarm_List.csv) |
| Model plant dengan fault injection, terpisah dari logika kontrol | `FB_PlantModel` (SCL) |
| HMI tiga layar: Overview, Pompa, Alarm | [spesifikasi HMI](docs/05_HMI_Spec.md) |

![Layar Overview saat RUNNING](docs/img/tahap6/overview_running.jpg)

## 2. Hasil

Grafik dibuat dari rekaman *Traces* TIA di PLCSIM, setiap 100 ms. Bukan dari simulasi Python.

![T03: pemakaian naik 10 ke 20 m³/h](docs/img/readme/respons_T03.svg)

![T05: VFD pompa duty fault](docs/img/readme/respons_T05.svg)

| Uji | Hasil di PLCSIM | Batas |
| --- | --- | --- |
| T02 · Start normal | Puncak 4,00 bar, masuk ± 0,1 bar setelah 25,4 s | < 4,7 bar, 70 s |
| T03 · Pemakaian 10 → 20 m³/h | Minimum 3,92 bar, tidak keluar ± 0,1 bar | >= 3,6 bar, 35 s |
| T04 · Pemakaian 20 → 10 m³/h | Maksimum 4,09 bar, tidak keluar ± 0,1 bar | <= 4,4 bar, 35 s |
| T05 · VFD duty fault | Minimum 3,61 bar, kembali ± 0,1 bar setelah 8,2 s | >= 3,2 bar, 45 s |

**FAT: 34 dari 34 uji lulus.** Bukti dan hasil lengkap ada di [06_FAT_Test_Plan.md](docs/06_FAT_Test_Plan.md).

FAT juga menemukan satu cacat: 2 dari 61 tekanan tombol Start di HMI hilang. Penyebabnya, bit perintah dibaca dan dihapus di tempat berbeda dalam satu siklus. Perbaikannya adalah `FC_HmiCmd`, yang menyalin perintah satu kali per siklus. Setelah itu 200 dari 200 tekanan terbaca. Setelah perbaikan, 20 uji diulang dan lulus. Empat belas uji lain tidak diulang, termasuk T03 dan T04, jadi hasilnya berasal dari program sebelum perbaikan.

## 3. Program PLC

| Blok | Network | Tugas |
| --- | --- | --- |
| `OB1 Main` | 6 | Urutan: perintah HMI, input analog, alarm, stasiun |
| `OB30` (100 ms) | 2 | Kontrol tekanan, lalu model plant |
| `OB100` | 2 | Nilai awal: STOPPED, semua perintah mati |
| `FC_HmiCmd` | 3 | Salinan perintah HMI per siklus |
| `FB_AnalogIn` | 8 | Scaling, sinyal rusak, batas |
| `FB_PumpVFD` | 25 | Mode, interlock, STW1/ZSW1, supervisi, jam operasi |
| `FB_DutyStandby` | 14 | Pemilihan duty, takeover, changeover |
| `FB_Station` | 21 | State: STOPPED, STARTING, RUNNING, TAKEOVER, FAULT |
| `FB_PressureCtrl` | 7 | Pembungkus `PID_Compact` V3.0 |
| `FB_Alarms` | 21 | Latch, acknowledge, reset, sirine, lampu |

Semua blok kontrol adalah ladder murni, compile 0 error dan 0 warning. Hanya model plant yang ditulis dalam SCL. Contoh saat online, takeover dan changeover di `FB_DutyStandby`:

![Ladder takeover saat online](docs/img/readme/ladder_takeover.jpg)

Penjelasan setiap network ada di [07_Ladder_Guide.md](docs/07_Ladder_Guide.md). Ekspor teksnya ada di [plc/lad/](plc/lad/).

## 4. Diagram elektrikal

[Diagram_Elektrikal.pdf](docs/electrical/Diagram_Elektrikal.pdf), 11 lembar: single line, daya, kontrol 24 VDC, STO, analog, daftar terminal, dan daftar kabel. Ukuran MCCB dan kabel dihitung dengan sumber yang ditulis di [docs/electrical/README.md](docs/electrical/README.md).

Diagram ini desain portofolio yang belum diperiksa. Jangan dipakai untuk membangun panel. Arus hubung singkat, pasal PUIL, dan jenis safety relay masih harus dipastikan.

## 5. Isi folder

```
├── docs/
│   ├── 01_FDS.md               cara kerja sistem
│   ├── 02_IO_List.csv          daftar I/O
│   ├── 03_Cause_Effect.csv     sebab dan akibat
│   ├── 04_Alarm_List.csv       23 alarm
│   ├── 05_HMI_Spec.md          layar HMI
│   ├── 06_FAT_Test_Plan.md     34 uji dan hasilnya
│   ├── 07_Ladder_Guide.md      penjelasan setiap network
│   ├── 08_Lessons_Learned.md   masalah dan solusinya
│   ├── electrical/             diagram, DXF, dan perhitungan
│   ├── data/                   rekaman trace (CSV)
│   └── video/                  video demo
├── plc/lad/          ekspor teks ladder (SIMATIC SD)
├── plc/scl/          model plant dan blok data
└── sim/              simulasi Python dan alat analisis
```

## 6. Menjalankan

**Uji logika tanpa TIA** (Python 3.10 ke atas dan `numpy`):

```powershell
python sim/test_tahap5.py
```

Uji ini menjalankan model logika ladder dan `FB_PlantModel`. Hasilnya bukan pengganti uji di PLCSIM.

**Di TIA Portal V20** (STEP 7 Professional, WinCC, dan S7-PLCSIM V20):

1. *Project* → *Retrieve*, pilih arsip `BoosterPump_v1.0.zap20`.
2. Klik `PLC_1`, lalu *Start simulation* dan download.
3. Klik `HMI_1`, lalu *Start simulation*.
4. Tekan **Start** di layar Overview. Tekanan mencapai 4,0 bar dalam sekitar 25 detik.
5. Untuk memberi gangguan, ubah nilai di watch table `WT_FAT`, misalnya `FaultVfdA` = 1.

## 7. Batasan

- Tidak ada sleep mode. Saat pemakaian nol, pompa tetap jalan tanpa aliran.
- Tidak ada lead/lag. Pemakaian di atas 20 m³/h membuat tekanan turun.
- Waktu siklus PID dikunci 0,1 s untuk PLCSIM. Pada CPU nyata, pengukuran otomatisnya harus dinyalakan lagi.
- ZSW1 bit 0, 1, dan 7 belum diverifikasi ke manual lengkap G120X.
- Alasan setiap batasan ada di [FDS bagian 17](docs/01_FDS.md#17-batasan-versi-1).
