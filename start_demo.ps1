# start_demo.ps1 now forwards to the platform launcher (DEC-081).
# The old receptionist (5174) and patient (5175) portals were removed; every role uses the web app on 5173.
& (Join-Path $PSScriptRoot "scripts\start_platform.ps1") @args
