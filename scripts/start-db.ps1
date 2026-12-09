$pgBin = "C:\Program Files\PostgreSQL\17\bin"
$pgData = Join-Path $PSScriptRoot "..\backend\.pgdata"
$pgLog = Join-Path $pgData "postgres.log"
& "$pgBin\pg_ctl.exe" -D $pgData -l $pgLog start

