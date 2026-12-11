$env:PYTHONIOENCODING="utf-8"
$env:QT_QPA_PLATFORM="offscreen"
$tests = @("test_logica","test_import_txt","test_clientes","test_licencia","test_tips","test_herr","test_fuentes","test_bd_oculta","test_ids","test_asistente","test_gui","test_tk","test_preferencias","test_detector_usb")
$total_fail = 0
foreach($t in $tests) {
    $out = python "_devtest/$t.py" 2>&1
    $fail = ($out | Select-String -SimpleMatch "  FAIL ")
    if($fail) {
        Write-Host "=== ${t}: FALLO ==="
        $fail | ForEach-Object { Write-Host "  $($_.Line)" }
        $total_fail++
    } else {
        Write-Host "=== ${t}: OK ==="
    }
}
Write-Host "Total suites con fallos: $total_fail"
