On Error Resume Next
Set WshShell = CreateObject("WScript.Shell")
target = "launcher.py"
If WScript.Arguments.Count > 0 Then
    target = WScript.Arguments(0)
End If
' 优先用 pyw（无控制台 Python 启动器），失败则回退 pythonw
rc = WshShell.Run("pyw " & target, 0, True)
If Err.Number <> 0 Or rc <> 0 Then
    WshShell.Run "pythonw " & target, 0, False
End If
