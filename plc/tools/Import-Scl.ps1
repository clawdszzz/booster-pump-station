<#
.SYNOPSIS
  Memasukkan file SCL dari repo ke project TIA Portal V20, lalu compile dan menampilkan semua pesannya.

.DESCRIPTION
  Satu arah: repo -> TIA. Blok bernama sama di project DITIMPA.
  Hanya untuk DB dan FB SCL (plc/scl). Blok LAD dikerjakan di TIA dan diekspor dengan Export-Lad.ps1.
  Skrip tidak menyimpan project. Simpan sendiri di TIA setelah hasilnya diperiksa.
  Exit code = jumlah error compile.

.EXAMPLE
  .\Import-Scl.ps1 -ProjectName BoosterPump
  .\Import-Scl.ps1 -ProjectName BoosterPump -CompileOnly
#>
param(
    [Parameter(Mandatory = $true)] [string] $ProjectName,
    [string[]] $File = @('01_DB_IO_Sim.scl', '02_FB_PlantModel.scl'),
    [string] $PlcName = 'PLC_1',
    [switch] $CompileOnly
)

$ErrorActionPreference = 'Stop'
$sclDir = Join-Path (Split-Path $PSScriptRoot -Parent) 'scl'
$dll = 'C:\Program Files\Siemens\Automation\Portal V20\PublicAPI\V20\Siemens.Engineering.dll'
[void][Reflection.Assembly]::LoadFrom($dll)

function Get-Service($object, [type] $type) {
    $method = [Siemens.Engineering.IEngineeringServiceProvider].GetMethod('GetService').MakeGenericMethod($type)
    $method.Invoke($object, $null)
}

function Get-PlcSoftware($items) {
    foreach ($item in $items) {
        $container = Get-Service $item ([Siemens.Engineering.HW.Features.SoftwareContainer])
        if ($container -and $container.Software -is [Siemens.Engineering.SW.PlcSoftware]) { $container.Software }
        Get-PlcSoftware $item.DeviceItems
    }
}

function Write-Message($messages, [int] $depth) {
    foreach ($m in $messages) {
        Write-Output ('{0}[{1}] {2} {3}' -f ('  ' * $depth), $m.State, $m.Path, $m.Description)
        Write-Message $m.Messages ($depth + 1)
    }
}

# Hanya menempel ke TIA yang membuka project yang diminta.
$process = [Siemens.Engineering.TiaPortal]::GetProcesses() |
    Where-Object { $_.ProjectPath -and $_.ProjectPath.BaseName -eq $ProjectName } |
    Select-Object -First 1
if (-not $process) { throw "Project '$ProjectName' tidak sedang terbuka di TIA Portal V20." }

Write-Output "Menunggu izin Openness di TIA Portal (PID $($process.Id))..."
$tia = $process.Attach()
$errors = 0
try {
    $project = $tia.Projects | Where-Object { $_.Name -eq $ProjectName } | Select-Object -First 1
    $plc = foreach ($device in $project.Devices) { Get-PlcSoftware $device.DeviceItems }
    $plc = $plc | Where-Object { $_.Name -eq $PlcName } | Select-Object -First 1
    if (-not $plc) { throw "PLC '$PlcName' tidak ditemukan di project." }

    if (-not $CompileOnly) {
        foreach ($name in $File) {
            $path = Join-Path $sclDir $name
            if (-not (Test-Path $path)) { throw "File tidak ditemukan: $path" }
            $sources = $plc.ExternalSourceGroup.ExternalSources
            $old = $sources.Find($name)
            if ($old) { $old.Delete() }
            $source = $sources.CreateFromFile($name, $path)
            $source.GenerateBlocksFromSource()
            Write-Output "Dibuat dari $name"
        }
    }

    $result = (Get-Service $plc ([Siemens.Engineering.Compiler.ICompilable])).Compile()
    $errors = $result.ErrorCount
    Write-Output "Compile software: $($result.State), error $($result.ErrorCount), warning $($result.WarningCount)"
    Write-Message $result.Messages 1
    Write-Output 'Blok:'
    foreach ($b in $plc.BlockGroup.Blocks) {
        Write-Output "  $($b.Name)  $($b.GetType().Name) $($b.Number)  $($b.ProgrammingLanguage)  konsisten=$($b.IsConsistent)"
    }
}
finally {
    # Melepas sambungan saja. TIA Portal tetap terbuka.
    $tia.Dispose()
}
exit $errors
