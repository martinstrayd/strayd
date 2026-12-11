$Owner="martinstrayd"
$Repo="strayd"
$Branch="main"

$Headers=@{
 Authorization="Bearer $PAT"
 Accept="application/vnd.github+json"
}

Get-ChildItem -Recurse -File |
ForEach-Object {

 $Relative=
 $_.FullName.Substring(
 (Get-Location).Path.Length+1
 )

 $GitHubPath=
 "tab/"+($Relative -replace "\\","/")

 $Bytes=
 [IO.File]::ReadAllBytes(
 $_.FullName
 )

 $Base64=
 [Convert]::ToBase64String(
 $Bytes
 )

 $Body=@{
  message="Upload $GitHubPath"
  content=$Base64
  branch=$Branch
 } | ConvertTo-Json

 Write-Host "Uploading $GitHubPath"

 try{

  Invoke-RestMethod `
   -Method Put `
   -Uri "https://api.github.com/repos/$Owner/$Repo/contents/$GitHubPath" `
   -Headers $Headers `
   -Body $Body `
   -ContentType "application/json"

 }catch{

  Write-Host $_

 }

}

$Report=@"

UPLOAD COMPLETE

https://martinstrayd.github.io/strayd/tab/

Songs:
$(Get-ChildItem -Directory |
Where-Object{
 Test-Path "$($_.FullName)\tab.txt"
} |
Select-Object -ExpandProperty Name)

"@

$Report | Set-Clipboard

Write-Host ""
Write-Host "Upload complete."
Write-Host "Report copied to clipboard."
