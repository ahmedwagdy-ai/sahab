OUT = "C:\\\\Users\\\\Hassan\\\\Desktop\\\\ytdl-app\\\\_test\\\\run\\\\out4"
def wait_for(expr, timeout=30, step=0.4):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = ev(expr)
        if v: return v
        time.sleep(step)
ev(f"cfg.folder='{OUT}';cfg.lang='ar';cfg.theme='dark';cfg.confirm=true;applyAll()")
ev("document.querySelector('#url').value='https://www.youtube.com/playlist?list=PLfake';document.querySelector('#url').dispatchEvent(new Event('input'));document.querySelector('#go').click()")
wait_for("document.querySelectorAll('.pi').length")
ev("document.querySelector('#dlg .db').scrollTop=260"); time.sleep(.4)
shot(RUN + "/dlg.png")
ev("document.querySelector('#dgo').click()")
wait_for("[...jobs.values()].some(j=>j.status==='downloading'&&j.idx>=1)")
time.sleep(1.2)
ev("document.querySelector('#advT').click()"); time.sleep(.3)
ev("document.querySelector('#scroll').scrollTop=0")
shot(RUN + "/main.png")
ev("document.querySelector('#scroll').scrollTop=999")
shot(RUN + "/main2.png")
# real tray icon present?
import subprocess
ps = r"""
Add-Type -AssemblyName UIAutomationClient
$r=[System.Windows.Automation.AutomationElement]::RootElement
$c=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty,'YouTube Downloader')
($r.FindAll([System.Windows.Automation.TreeScope]::Descendants,$c) | ForEach-Object { $_.Current.ControlType.ProgrammaticName + ':' + $_.Current.ClassName }) -join ';'
"""
print("UIA 'YouTube Downloader' elements:", subprocess.run(["powershell.exe","-NoProfile","-Command",ps],capture_output=True,text=True,timeout=60).stdout.strip()[:300])
