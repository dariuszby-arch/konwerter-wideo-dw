"""Portable Windows entry point; all paths are relative to the unpacked app."""
import os,runpy,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parent
os.environ['TCL_LIBRARY']=str(root/'runtime/tcl/tcl8.6')
os.environ['TK_LIBRARY']=str(root/'runtime/tcl/tk8.6')
_dll_path=os.add_dll_directory(str(root/'runtime/DLLs'))
sys.frozen=True
sys._MEIPASS=str(root)
sys.executable=os.environ['KONWERTER_ONEFILE_EXE']
sys.argv[0]=sys.executable
try:
    runpy.run_path(str(root/'Konwerter_Wideo_2_6_18_GPU.py'),run_name='__main__')
except Exception:
    error=traceback.format_exc()
    folder=Path(os.environ.get('LOCALAPPDATA',str(root)))/'KonwerterWideo'
    folder.mkdir(parents=True,exist_ok=True)
    log=folder/'start_2_6_18_GPU.log'
    log.write_text(error,encoding='utf-8')
    import ctypes
    ctypes.windll.user32.MessageBoxW(0,'Nie można uruchomić programu. Szczegóły:\n'+str(log)+'\n\n'+error[-1000:],'Konwerter Wideo',0x10)
    raise SystemExit(2)
