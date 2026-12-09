$pgBin = "C:\Program Files\PostgreSQL\17\bin"
$pgData = Join-Path $PSScriptRoot "..\backend\.pgdata"
& "$pgBin\pg_ctl.exe" -D $pgData stop

