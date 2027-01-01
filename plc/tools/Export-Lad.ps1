<#
.SYNOPSIS
  Ekspor blok PLC dari TIA Portal V20 ke teks SIMATIC SD (.s7dcl + .s7res).

.DESCRIPTION
  Satu arah: TIA -> repo. Skrip ini tidak pernah mengimpor, mengubah, atau menyimpan project.
  Project harus sudah terbuka di TIA Portal V20 dan blok sudah di-compile.
  Saat pertama kali dijalankan, TIA menampilkan permintaan izin "Openness access".
  Periksa nama programnya, lalu setujui sendiri di TIA.

  Format SIMATIC SD hanya mendukung blok LAD murni, DB, dan UDT.
  Blok yang tidak didukung dilaporkan GAGAL, tidak dilewati diam-diam.

.EXAMPLE
  .\Export-Lad.ps1 -ProjectName BoosterPump_G0 -Block FB_G0_Rung
#>
param(
    [Parameter(Mandatory = $true)] [string]   $ProjectName,
    [Parameter(Mandatory = $true)] [string[]] $Block,
    [string] $PlcName = 'PLC_1',
    [string] $OutDir
)

$ErrorActionPreference = 'Stop'
# Diisi di sini karena $PSScriptRoot masih kosong di blok param pada PowerShell 5.1.
if (-not $OutDir) { $OutDir = Join-Path (Split-Path $PSScriptRoot -Parent) 'lad' }
$dll = 'C:\Program Files\Siemens\Automation\Portal V20\PublicAPI\V20\Siemens.Engineering.dll'
[void][Reflection.Assembly]::LoadFrom($dll)

function Get-PlcSoftware($items) {
    foreach ($item in $items) {
        $method = [Siemens.Engineering.IEngineeringServiceProvider].GetMethod('GetService').MakeGenericMethod(
            [Siemens.Engineering.HW.Features.SoftwareContainer])
        $container = $method.Invoke($item, $null)
        if ($container -and $container.Software -is [Siemens.Engineering.SW.PlcSoftware]) { $container.Software }
        Get-PlcSoftware $item.DeviceItems
    }
}

function Find-Block($group, [string] $name) {
    $found = $group.Blocks.Find($name)
    if ($found) { return $found }
    foreach ($sub in $group.Groups) {
        $found = Find-Block $sub $name
        if ($found) { return $found }
    }
}

# Hanya menempel ke TIA yang membuka project yang diminta.
$process = [Siemens.Engineering.TiaPortal]::GetProcesses() |
    Where-Object { $_.ProjectPath -and $_.ProjectPath.BaseName -eq $ProjectName } |
    Select-Object -First 1
if (-not $process) { throw "Project '$ProjectName' tidak sedang terbuka di TIA Portal V20." }

Write-Output "Menunggu izin Openness di TIA Portal (PID $($process.Id))..."
$tia  = $process.Attach()
$temp = Join-Path ([IO.Path]::GetTempPath()) ('lad_' + [guid]::NewGuid().ToString('N'))
$failed = 0

try {
    $project = $tia.Projects | Where-Object { $_.Name -eq $ProjectName } | Select-Object -First 1
    $plc = foreach ($device in $project.Devices) { Get-PlcSoftware $device.DeviceItems }
    $plc = $plc | Where-Object { $_.Name -eq $PlcName } | Select-Object -First 1
    if (-not $plc) { throw "PLC '$PlcName' tidak ditemukan di project." }

    [void](New-Item -ItemType Directory -Force $temp)
    [void](New-Item -ItemType Directory -Force $OutDir)

    foreach ($name in $Block) {
        try {
            $target = Find-Block $plc.BlockGroup $name
            if (-not $target) { throw 'blok tidak ditemukan' }
            $result = $target.ExportAsDocuments([IO.DirectoryInfo]$temp, $name)
            $files  = @(Get-ChildItem $temp -File | Where-Object { $_.BaseName -eq $name })
            if (-not $files) { throw "tidak ada file yang dihasilkan (State = $($result.State))" }
            # Salin setelah ekspor berhasil, supaya file lama tidak rusak jika ekspor gagal.
            $files | Copy-Item -Destination $OutDir -Force
            Write-Output "OK     $name ($($target.ProgrammingLanguage)) -> $($files.Name -join ', ')"
        }
        catch {
            $failed++
            Write-Output "GAGAL  $name : $($_.Exception.GetBaseException().Message)"
        }
    }
}
finally {
    # Melepas sambungan saja. TIA Portal tetap terbuka.
    $tia.Dispose()
    if (Test-Path $temp) { Remove-Item $temp -Recurse -Force }
}

exit $failed
