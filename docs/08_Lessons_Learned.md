# 08 · Lessons Learned

Masalah nyata yang terjadi di proyek ini dan solusinya. Hanya masalah yang benar-benar dialami yang dicatat.

## Tahap 0 · Gerbang G0 (25 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 1 | Dialog download tidak menemukan CPU, padahal instance PLCSIM menyala | Dialog terbuka sebelum instance selesai menyala. *Start search* ulang tidak membantu | Klik *Cancel*, lalu buka *Download to device* lagi |
| 2 | *Hardware and software (rebuild all)* tidak ada di menu *Compile* | V20 memisahkannya menjadi *Hardware (rebuild all)* dan *Software (rebuild all)* | Pakai *Hardware and software (only changes)*. Checklist sudah dikoreksi |
| 3 | Compile melaporkan 1 warning, tetapi isinya tidak terlihat | Filter warning di tab *Compile* mati | Aktifkan ikon segitiga kuning |
| 4 | Blok OB30 baru memakai SCL | SCL adalah bahasa bawaan di dialog *Add new block* | Pilih LAD sebelum klik OK |
| 5 | Tag masuk ke pin `PID_Compact` yang salah | Tata letak blok bergeser setelah pin tersembunyi dibuka | Buka semua pin dulu, baru isi tag. Cek ulang setiap pin |
| 6 | Setelah HMI ditambahkan, download tidak langsung bisa mencari CPU | PLC sudah masuk subnet, jadi subnet harus dipilih | *Connection to interface/subnet* = `PN/IE_1` |
| 7 | Project tidak terbuka lewat *Portal view* setelah laptop restart | Belum diketahui | Buka lewat *Project view* → *Project* → *Open* |
| 8 | Tidak ada menu ekspor SIMATIC SD untuk blok LAD | Dokumentasi V20 hanya menjelaskan ekspor lewat Openness | Skrip `plc/tools/Export-Lad.ps1` |
| 9 | Skrip ekspor gagal: `Join-Path ... empty string` | `$PSScriptRoot` masih kosong di blok `param` pada PowerShell 5.1 | Isi nilai bawaan `OutDir` setelah blok `param` |

## Tahap 2 · Model plant (25 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 10 | Model VFD melaporkan "jalan" (ZSW1 bit 2 = 1) setelah fault di-acknowledge, padahal tidak ada perintah start | Bit 2 dihitung dari kecepatan yang belum nol, sehingga pompa yang masih meluncur dianggap beroperasi | Status operasi disimpan sendiri di `Operating` dan hanya kembali 1 lewat start baru. Ditemukan oleh `sim/test_plant_model.py` |
| 11 | *Start search* abu-abu di dialog download setelah *Start simulation* | Sama seperti nomor 1: dialog terbuka sebelum instance PLCSIM selesai menyala | *Cancel*, lalu *Download to device* lagi. CPU langsung ditemukan |

## Tahap 3 · Blok analog dan pompa (25 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 12 | Tag di kotak `LIMIT` masuk ke pin yang salah: `Sig.Value` ada di `MX`, bukan `OUT` | Network lebih lebar dari layar, sehingga tampilan bergeser saat pin diisi. Masalahnya sama dengan nomor 5 | Lipat *Project tree* supaya seluruh rung terlihat, lalu cek ulang setiap pin. Ditemukan sebelum compile |
| 13 | Isi pin pertama di `NORM_X`, `SCALE_X` (konstanta), dan `LIMIT` (tag) tidak tersimpan, lalu isi pin bergeser | Tipe kotak masih `???`. Pin pertama belum bisa menerima nilai sebelum tipenya diketahui | Lewati pin itu, isi dulu pin yang memakai tag, lalu kembali ke pin yang kosong |
| 14 | Network 16: cabang `ManRun` menutup sebelum `AutoRun`, sehingga start manual ikut menunggu perintah Auto | Tombol *Close branch* menyambung ke titik terdekat, bukan ke ujung rangkaian | Tarik ujung cabang ke titik yang benar. Compile tidak akan menemukan kesalahan ini. Ditemukan saat network dicek di layar |
| 15 | Isi pin pompa B di OB1 bergeser, mulai dari `AutoRun` | Satu nama tag tidak masuk, dan isi berikutnya mengisi pin yang salah | Semua pin diperbaiki dan pompa A dan B dicek ulang satu per satu. TIA hanya menolak jika tipenya berbeda, jadi pin sejenis tetap harus dicek dengan mata |

## Tahap 4 · Alarm, duty/standby, dan stasiun (25 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 16 | Skrip impor gagal: *Security error. The operation has timed out* | Dialog izin Openness tidak dijawab selama sekitar 6 menit | Jalankan skrip lagi dan jawab dialognya segera |
| 17 | Operand bertipe UDT (`DB_Alarms.W1`, `DB_Pumps.A`) berubah menjadi salah satu anggotanya | Menekan Enter dua kali membuka isi struct | Ketik nama tag, lalu klik area kosong |
| 18 | Baris watch table saling menimpa saat nama tag diketik berurutan | Baris baru belum siap ketika nama berikutnya masuk | Tarik semua tag dari *Details view*, atau klik barisnya dulu sebelum mengetik |

## Tahap 5 · PID tekanan dan tuning (25 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 19 | *Configuration* `PID_Pressure` menolak *Substitute output value* 0,0 | Nilainya harus di dalam batas output 70-100% | Isi 70,0 |
| 20 | Perintah lama ikut siap terkirim saat *Modify all once* ditekan | Ctrl+F2 juga mengisi *Modify value* dan mencentang barisnya | Perintah dan angka dipisah: perintah Bool di `WT_Stasiun` dengan Ctrl+F2, angka di `WT_PID` dengan *Modify all once*. Kosongkan `WT_Stasiun` setelah selesai |
| 21 | Tekanan terendah tidak terlihat di watch table | Nilai diperbarui terlalu lambat | *Traces*, 100 ms dari OB30, diekspor ke CSV |
| 22 | *Compile* dan *Download* tidak bereaksi saat online | PLC_1 dipilih, dan ikonnya mati dalam keadaan online | Pilih folder *Technology objects* atau *Program blocks*, lalu compile |

## Tahap 6 · HMI (25 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 23 | TIA Portal tertutup sendiri saat tag HMI diimpor kedua kali | Tidak diketahui. Terjadi saat impor menimpa tag yang sudah ada | Buka project lagi dan mulai dari HMI baru. Impor sekali saja, lalu ubah di editor |
| 24 | Tombol navigasi ke Overview tidak valid setelah impor layar | Tautan `ActivateScreen` ke layar bernama "Overview" tidak dikenali saat impor | Pilih ulang layarnya di *Events*. Compile menemukan kesalahan ini |
| 25 | `AcknowledgeAlarm` tidak ada, dan tag internal ditolak sebagai *PLC acknowledgment tag* | Batas panel Basic | Satu grup alarm, ditambah `AlarmViewAcknowledgeAlarm` pada tombol |
| 26 | Ikon alarm tetap berkedip dengan angka 0 setelah Reset | Alarm sudah hilang di PLC, tetapi belum di-acknowledge di HMI | Reset ikut meng-acknowledge lewat *Alarm view* kecil yang tertutup panel. Ditemukan saat uji H11 tanpa acknowledge |
| 27 | Ikon alarm tidak bisa membuka layar | *Alarm indicator* di panel Basic hanya punya `ShowAlarmWindow` | Ikon hanya tampilan, layar Alarm dibuka lewat navigasi |
| 28 | Warna kelas alarm tidak tampil | *Alarm class colors* mati di *Runtime settings* | Aktifkan opsi itu |
| 29 | Lebar kolom *Alarm view* kembali semula | Mode *Edit* ditutup dengan Escape, yang membatalkan perubahan | Tutup dengan klik di luar objek |
| 30 | Batas nilai tag tidak bisa diimpor lewat Openness | Tidak didukung | Impor xlsx dari editor *HMI tags*. *HMI alarms* juga bisa |
| 31 | Simpan lewat Openness ditolak: *not permitted in online mode* | TIA sedang online ke PLC | *Go offline* dulu |

## Tahap 6 · FAT (28 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 32 | 2 dari 61 tekanan Start di HMI hilang tanpa pesan apa pun | Bit ditulis HMI setelah network 4 membacanya, lalu dihapus network 22 pada siklus yang sama | Baca bit HMI satu kali di awal OB1 (`FC_HmiCmd`), dan hapus hanya jika hasil bacanya 1. Setelah itu 200 dari 200 tekanan terbaca. Lihat [06_FAT_Test_Plan.md](06_FAT_Test_Plan.md) bagian 7 |
| 33 | Kejadian singkat (A11, urutan takeover) tidak terlihat di layar | Watch table dan HMI diperbarui terlalu lambat | Dua trace paralel 100 ms, masing-masing 16 sinyal, diekspor ke CSV dan dibaca `sim/analyze_fat.py`. Satu rekaman cukup sekitar 10 menit |
| 34 | Retain `DutyB` tidak terbukti jika nilainya sama dengan nilai awal | Nilai awal `DutyB` adalah 1 | Pada T31, jalankan dulu dengan duty A (`DutyB` = 0), baru CPU STOP dan RUN |
| 35 | Hasil 0 hilang dari 61 tekanan belum membuktikan perbaikan | Dengan tingkat kehilangan 3%, hasil itu masih muncul sekitar 13% secara kebetulan | Ukur 200 tekanan. `MsgTime` dipersingkat sementara supaya setiap tekanan punya denyut `StartRejected` sendiri |
| 36 | *Find and replace* di editor LAD tidak menemukan operand | Tidak diketahui. Dicoba di V20 pada operand `DB_Hmi` | Ganti operand satu per satu, lalu periksa sisanya dengan *Cross-references* pada DB lama dan DB baru |

## Tahap 7 · Dokumen dan video (28 Desember 2026)

| # | Masalah | Penyebab | Solusi |
| --- | --- | --- | --- |
| 37 | Dialog *Archive* menunjuk ke folder project lain | TIA mengingat folder terakhir | Selalu ganti *Target path* sebelum menekan *Archive* |
| 38 | Waktu pulih T05 tertulis 6,1 s, seharusnya 8,2 s | `sim/analyze_fat.py` menghitung dari peristiwa terakhir (A18), bukan dari gangguan | Ukur dari gangguan. Ketahuan saat grafik README dibuat dari rekaman yang sama |
| 39 | VFD yang disambung berantai memutus pompa standby | Port PROFINET VFD-101A mati saat Q-101A dibuka | Semua perangkat ke satu switch. Tidak terlihat di simulasi, karena model menganggap komunikasi A dan B terpisah |
| 40 | AutoCAD tidak terpasang | - | Gambar dibuat script menjadi PDF dan DXF. DWG dibuat dari DXF di AutoCAD |
