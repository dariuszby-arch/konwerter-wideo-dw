"""Run with an isolated Tk display; verifies the actual warning row and summary."""
import importlib.util,json,os,tempfile,tkinter as tk
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('gui_review',ROOT/'Konwerter_Wideo.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from tkinter import ttk,filedialog,messagebox
m.tk=tk;m.ttk=ttk;m.filedialog=filedialog;m.messagebox=messagebox
with tempfile.TemporaryDirectory() as tmp:
 os.environ['XDG_CONFIG_HOME']=tmp
 root=tk.Tk();app=m.ConverterApp(root)
 try:
  source=Path(tmp)/'movie.mp4';source.write_bytes(b'placeholder')
  entry=dict(id='review',path=str(source),filter='',enabled=True,status='verify',output='',message='')
  app.entries=[entry];app.current_ids=['review'];app.current_index=0;app.running=True;app.completed=0
  app.current_settings=dict(m.DEFAULTS);app.progress_rows={};app.fatal_error='';app.was_cancelled=False;app.job_dir=None;app.job=None;app.closing=False;app._refresh_tree()
  app._handle_event(dict(type='item_end',index=0,status='review',output=str(source),message='Sprawdź A/V'))
  root.update()
  assert app.file_progress['value']==100
  assert app.tree.set('review','status')=='100% · Do sprawdzenia A/V'
  assert 'review' in app.tree.item('review','tags')
  assert app.tree.tag_configure('review')['foreground']==m.UI_COLORS['ORANGE']
  app._finish_job(3);root.update()
  assert 'Do sprawdzenia A/V: 1' in app.summary_var.get() and 'Błędy: 0' in app.summary_var.get()
  assert 'wymagają sprawdzenia' in app.stage_var.get()
  assert app._read_queue(app._queue_path())[0]['status']=='review'
  print(json.dumps(dict(ok=True,actual_Tk=True,warning_colour=True,progress_100=True,queue_persisted=True,summary_review_1_errors_0=True)))
 finally:app._destroy()
