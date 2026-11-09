import json,os,sys,tempfile
os.environ.setdefault('DBUS_SESSION_BUS_ADDRESS',f'unix:path=/run/user/{os.getuid()}/bus')
import dbus,dbus.mainloop.glib,dbus.service
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True);bus=dbus.SessionBus();loop=GLib.MainLoop();result=[]
class Receiver(dbus.service.Object):
 @dbus.service.method('org.waydroid.CloseTest',in_signature='s',out_signature='')
 def record(self,payload):result.append(json.loads(str(payload)));loop.quit()
receiver_name='org.waydroid.CloseTest.p'+str(os.getpid());name=dbus.service.BusName(receiver_name,bus);receiver=Receiver(bus,'/Test')
command=sys.argv[1] if len(sys.argv)>1 else 'list'
script='''
var command=%s, receiver=%s;
var windows=workspace.windowList ? workspace.windowList() : workspace.clientList();
var matches=windows.filter(w=>String(w.resourceClass).toLowerCase().indexOf("waydroid")>=0);
var result={windows:matches.map(w=>({id:String(w.internalId),caption:w.caption,resourceClass:String(w.resourceClass),active:w.active,width:w.frameGeometry.width,height:w.frameGeometry.height}))};
if(command==="close-main") {
 var main=matches.filter(w=>String(w.resourceClass).toLowerCase()==="waydroid");
 result.matched=main.length;
 if(main.length===1) {main[0].closeWindow();result.closed=true;}
}
callDBus(receiver,"/Test","org.waydroid.CloseTest","record",JSON.stringify(result));
'''%(json.dumps(command),json.dumps(receiver_name))
api=dbus.Interface(bus.get_object('org.kde.KWin','/Scripting'),'org.kde.kwin.Scripting');plugin='waydroid-close-test-'+str(os.getpid())
with tempfile.NamedTemporaryFile(mode='w',suffix='.js') as f:
 f.write(script);f.flush();ident=bus.call_blocking('org.kde.KWin','/Scripting','org.kde.kwin.Scripting','loadScript','ss',(f.name,plugin));assert ident>=0
 try:
  dbus.Interface(bus.get_object('org.kde.KWin','/'+str(ident)),'org.kde.kwin.Script').run()
  GLib.timeout_add_seconds(5,lambda:(loop.quit(),False)[1])
  if not result:loop.run()
 finally:api.unloadScript(plugin)
assert result,'KWin did not answer';print(json.dumps(result[0]))
