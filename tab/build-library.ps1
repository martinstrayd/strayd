$DefaultSong = "kundacafe-martin-strayd-singles"

$Songs = @()

Get-ChildItem -Directory | ForEach-Object {

    if(Test-Path "$($_.FullName)\tab.txt"){

        $Songs += [PSCustomObject]@{
            title   = ($_.Name -replace '-', ' ')
            folder  = $_.Name
            default = ($_.Name -eq $DefaultSong)
            video   = ""
            gp5     = Test-Path "$($_.FullName)\tab.gp5"
            midi    = Test-Path "$($_.FullName)\performance.mid"
        }
    }
}

$Songs |
ConvertTo-Json -Depth 5 |
Set-Content songs.json -Encoding UTF8

Write-Host ""
Write-Host "Library created."
Write-Host "$($Songs.Count) songs found."
Write-Host ""

$Songs |
Format-Table title,folder |
Out-String |
Set-Clipboard

Write-Host "Song list copied to clipboard."
