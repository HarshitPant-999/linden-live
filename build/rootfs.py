"""Assemble a deterministic Debian amd64 newc archive without root or host settings."""
import glob, os, re, shutil, stat, struct, subprocess, sys
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
os.chdir(BASE)
EPOCH=int(os.environ.get('SOURCE_DATE_EPOCH','1796083200'))
LIB=Path('/usr/lib/x86_64-linux-gnu')
files={}
objects=set()

def add(name, data=b'', mode=0o644, kind=stat.S_IFREG):
    name=str(name).lstrip('/')
    assert name and '..' not in name.split('/')
    files[name]=(mode|kind,data)

def link(name,to):
    add(name,to.encode(),0o777,stat.S_IFLNK)

def folder(name,mode=0o755):
    add(name,b'',mode,stat.S_IFDIR)

def text(name,value,mode=0o644):
    add(name,(value.strip()+'\n').encode(),mode)

def put(path,dest=None,elf=False):
    p=Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)
    dest=str(dest or p).lstrip('/')
    if p.is_symlink() and not dest.startswith(('opt/firefox','usr/lib/','usr/bin/','usr/share/')):
        raise ValueError(f'unexpected link {path}')
    add(dest,p,0o755 if p.stat().st_mode & 0o111 else 0o644)
    if elf: objects.add(p)

def tree(src,dest=None,skip=()):
    src=Path(src)
    if not src.is_dir():raise FileNotFoundError(src)
    for p in sorted(src.rglob('*')):
        rel=p.relative_to(src)
        if any(x in skip or x=='__pycache__' or x.endswith(('.pyc','.log')) for x in rel.parts): continue
        target=Path(dest or src)/rel
        if p.is_symlink():
            raw=os.readlink(p)
            if raw.startswith(('/home/','/root/','/run/','/tmp/')): raise ValueError(p)
            link(target,raw)
        elif p.is_file():put(p,target,'.so' in p.name)
        elif p.is_dir():folder(target)

def runtime():
    for d in 'proc sys dev dev/pts dev/shm var/tmp var/lib/dbus var/lib/xkb var/log var/cache run tmp home/live home/live/Documents root etc etc/X11 etc/fonts usr/lib usr/bin usr/share usr/local/share mnt media media/Library opt/linden etc/dbus-1/session.d usr/share/dbus-1/session.d'.split():
        folder(d,0o1777 if d in ['tmp','var/tmp','dev/shm'] else 0o755)
    for a,b in [('bin','usr/bin'),('sbin','usr/bin'),('usr/sbin','bin'),('lib','usr/lib'),
                ('lib64/ld-linux-x86-64.so.2','/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2'),
                ('var/run','/run'),('etc/mtab','/proc/mounts')]:
        link(a,b)
    put(LIB/'ld-linux-x86-64.so.2')
    bb=Path('/bin/busybox')
    put(bb,'usr/bin/busybox',True)
    applets=subprocess.check_output([bb,'--list'],text=True).split()
    for cmd in applets:
        if cmd not in ['busybox','login','su','telnetd','httpd','ftpd','passwd']:
            link('usr/bin/'+cmd,'busybox')
    for cmd in '''python3.11 dbus-daemon dbus-uuidgen dbus-run-session dbus-launch
              xfwm4 xfconf-query xfsettingsd thunar xfce4-terminal xgamma xrandr
              xauth mcookie xdpyinfo xmodmap xkbcomp xset xsetroot xprop pdftotext
              fc-match fc-cache setpriv ip udevadm'''.split():
        path=shutil.which(cmd,path='/usr/bin:/usr/sbin:/bin:/sbin')
        if not path:raise FileNotFoundError(cmd)
        put(path,'usr/bin/'+cmd,True)
    link('usr/bin/python3','python3.11')
    link('usr/bin/Thunar','thunar')
    link('usr/bin/systemd-udevd','udevadm')
    link('usr/bin/x-terminal-emulator','xfce4-terminal')
    put('/usr/lib/xorg/Xorg','usr/lib/xorg/Xorg',True)
    modules=Path('/usr/lib/xorg/modules')
    for name in ['drivers/modesetting_drv.so','drivers/fbdev_drv.so','input/libinput_drv.so']:
        put(modules/name,elf=True)
    for p in modules.glob('*.so'):put(p,elf=True)
    tree(modules/'extensions')
    for rule in ('50-udev-default','60-input-id','60-persistent-input','70-mouse','80-libinput-device-groups'):
        path=Path('/lib/udev/rules.d/'+rule+'.rules')
        if path.exists():put(path,'usr/lib/udev/rules.d/'+path.name)
    for name in ('10-quirks.conf','40-libinput.conf'):
        if name=='40-libinput.conf' or Path('/usr/share/X11/xorg.conf.d/'+name).exists():put('/usr/share/X11/xorg.conf.d/'+name)
    put(LIB/'xfce4/xfconf/xfconfd',elf=True)
    for name in ('org.xfce.Xfconf','org.xfce.Thunar'):
        put('/usr/share/dbus-1/services/'+name+'.service')
    put('/usr/share/dbus-1/session.conf')
    for d in ('/usr/share/X11/xkb','/usr/share/X11/locale','/usr/share/mime',
              '/usr/share/themes/Default/xfwm4','/usr/share/xfwm4','/usr/share/fonts/truetype/dejavu',
              '/usr/share/terminfo/x','/usr/share/poppler','/usr/lib/locale/C.utf8',
              '/usr/lib/python3.11','/usr/lib/python3/dist-packages/gi',
              str(LIB/'gdk-pixbuf-2.0/2.10.0')):
        tree(d,skip=('test','tests','idlelib','ensurepip','distutils','turtledemo','sitecustomize.py'))
    for data in ('/usr/share/X11/XErrorDB','/usr/share/X11/rgb.txt','/usr/share/zoneinfo/Etc/UTC'):
        if Path(data).is_file():put(data)
    tree('/lib/terminfo','usr/lib/terminfo')
    put('/usr/share/glib-2.0/schemas/gschemas.compiled')
    for p in (LIB/'girepository-1.0').glob('*.typelib'):
        if p.name.split('-')[0] in 'Gtk GLib Gdk Gio GModule GObject Pango PangoCairo PangoFT2 GdkPixbuf Atk cairo freetype2 fontconfig xlib xft xrandr GdkX11 HarfBuzz'.split():
            put(p)
    for name in ['libgirepository-1.0.so.1','libgtk-3.so.0','libgdk-3.so.0','libGLESv2.so.2','libGL.so.1','libEGL.so.1','libGLX.so.0','libX11.so.6','libXcursor.so.1','libasound.so.2','libdbus-glib-1.so.2','libnss_files.so.2','libnss_dns.so.2','libnss3.so','libnssutil3.so','libnspr4.so','libsmime3.so','libsoftokn3.so','libfreeblpriv3.so','libXt.so.6','libXss.so.1','libXtst.so.6','libXinerama.so.1','libpciaccess.so.0','libxkbcommon.so.0','libxklavier.so.16','libEGL_mesa.so.0','libGLX_mesa.so.0','libGLESv2.so.2']:
        if (LIB/name).is_file(): put(LIB/name,elf=True)
    for d in ('16x16','24x24','48x48','scalable','cursors'):
        tree('/usr/share/icons/Adwaita/'+d)
    put('/usr/share/icons/Adwaita/index.theme')
    link('usr/share/icons/default','Adwaita')
    for src in ('/usr/share/X11/xkb/rules/evdev','/usr/share/X11/xkb/rules/base'):
        if Path(src).is_symlink():add(src,Path(src))
    # Firefox is launched without external network interfaces or a host profile.
    ff=Path(os.environ.get('FIREFOX_DIR','/usr/lib/firefox-esr'))
    binary='firefox-esr' if (ff/'firefox-esr').is_file() else 'firefox'
    for f in sorted(ff.iterdir()):
        if f.name in ('distribution','defaults','updates','dictionaries','profiles','browser','crashreporter','updater','pingsender'):continue
        if f.is_file() and (f.name.endswith(('.so','.ja','.ini','.list','.sig','.chk','.json')) or f.name in ('firefox','firefox-esr','firefox-bin','glxtest','vaapitest')):
            put(f,'opt/firefox/'+f.name,elf=not f.name.endswith(('.ja','.ini','.list','.sig','.chk','.json')))
    put(ff/'browser/omni.ja','opt/firefox/browser/omni.ja')
    if (ff/'browser/chrome/icons').is_dir():tree(ff/'browser/chrome/icons','opt/firefox/browser/chrome/icons')
    text('usr/bin/firefox', '#!/bin/sh\nexec /opt/firefox/'+binary+' "$@"',0o755)
    text('opt/firefox/distribution/policies.json','{"policies":{"DisableTelemetry":true,"DisableAppUpdate":true,"DisableFirefoxStudies":true,"DontCheckDefaultBrowser":true,"DisablePocket":true,"OverrideFirstRunPage":"","OverridePostUpdatePage":"","DisableFirefoxAccounts":true}}')
    text('etc/passwd','''root:x:0:0:root:/root:/bin/sh
live:x:1000:1000:Linden:/home/live:/bin/sh
nobody:x:65534:65534:nobody:/:/bin/false''')
    text('etc/group','''root:x:0:
tty:x:5:
disk:x:6:
audio:x:29:
video:x:44:live
input:x:105:
render:x:106:live
live:x:1000:
nogroup:x:65534:''')
    text('etc/os-release','NAME="Linden Live"\nID=linden\nID_LIKE=debian\nVERSION_ID="0.1"\nPRETTY_NAME="Linden Live 0.1 · Debian 12"')
    text('etc/hosts','127.0.0.1 localhost linden\n::1 localhost')
    text('etc/nsswitch.conf','passwd: files\ngroup: files\nhosts: files')
    text('etc/fonts/fonts.conf','''<?xml version="1.0"?>
<fontconfig><dir>/usr/share/fonts</dir><cachedir>/var/cache/fontconfig</cachedir><cachedir prefix="xdg">fontconfig</cachedir>
<alias><family>sans-serif</family><prefer><family>DejaVu Sans</family></prefer></alias>
<alias><family>monospace</family><prefer><family>DejaVu Sans Mono</family></prefer></alias></fontconfig>''')
    text('etc/X11/xorg.conf.d/15-live.conf','''Section "ServerFlags"
    Option "AutoAddDevices" "true"
    Option "AllowEmptyInput" "true"
EndSection
Section "OutputClass"
    Identifier "Linden virtual graphics"
    MatchDriver "bochs-drm|virtio_gpu|qxl"
    Driver "modesetting"
    Option "AccelMethod" "none"
EndSection''')
    text('home/live/.config/gtk-3.0/settings.ini','[Settings]\ngtk-icon-theme-name=Adwaita\ngtk-font-name=DejaVu Sans 10')
    text('home/live/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml','''<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfwm4" version="1.0"><property name="general" type="empty"><property name="use_compositing" type="bool" value="false"/><property name="theme" type="string" value="Default"/></property></channel>''')
    for p in Path('examples').glob('*.md'):put(p,'home/live/Documents/'+p.name)
    put('build/init','init')
    put('build/session','usr/bin/linden-session')
    for name in ['engine.py','desk.py','localweb.py']:
        put('desktop/'+name,'opt/linden/desktop/'+name)
    tree('out/web','opt/linden/web')
    for name in files:
        if name.startswith('opt/linden/web/') and (name.endswith(('.log','.key','.pem','.db','.sqlite')) or any(part.startswith('.') for part in name.split('/'))):
            raise ValueError('Unexpected web input: '+name)
    if not files['init'][0]&0o111 or not files['usr/bin/linden-session'][0]&0o111:
        raise ValueError('Boot scripts must be executable')
    put('LICENSE','opt/linden/LICENSE')
    for pkg in ('linux-image-'+KVER,'busybox','xfwm4','xfce4-terminal','thunar','python3.11','python3-gi','firefox-esr','xserver-xorg-core','grub-common','libgtk-3-0','poppler-utils','fonts-dejavu-core'):
        f=Path('/usr/share/doc')/pkg/'copyright'
        if f.is_file(): put(f)

def drivers():
    root=Path('/lib/modules')/KVER
    desc={}
    for ln in (root/'modules.dep').read_text().splitlines():
        k,v=ln.split(':',1)
        desc[k]=v.split()
    names={Path(f).name.split('.')[0].replace('-','_'):f for f in desc}
    ordered={}
    def add_driver(k):
        if k in ordered: return
        for dep in reversed(desc[k]):add_driver(dep)
        ordered[k]=None
    for name in 'evdev psmouse mousedev virtio_pci 9pnet_virtio 9p virtio_input virtio_rng xhci_pci ehci_pci ohci_pci uhci_hcd hid_generic usbhid bochs virtio_gpu qxl cirrus vboxvideo'.split():
        if name in names:add_driver(names[name])
    if not all(s in names for s in ['bochs','virtio_gpu','evdev','psmouse']):raise RuntimeError('Missing VM drivers')
    paths=[]
    for f in ordered:
        dst='usr/lib/linden-drivers/'+Path(f).name
        put(root/f,dst)
        paths.append('/'+dst)
    text('etc/linden-drivers','\n'.join(paths))

def libraries():
    # Scan only the selected executables and their ELF dependency closure.
    paths=set()
    todo=set(objects)
    for name in ['libpango-1.0.so.0','libpangocairo-1.0.so.0','libatk-1.0.so.0','libgdk_pixbuf-2.0.so.0','libgobject-2.0.so.0','libgio-2.0.so.0','libcairo.so.2']:
        put(LIB/name,elf=True)
        todo.add(LIB/name)
    while todo:
        subset=sorted(todo)[:90]
        paths.update(subset)
        todo.difference_update(subset)
        out=subprocess.run(['objdump','-p',*map(str,subset)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={'LC_ALL':'C','PATH':'/usr/bin:/bin'},text=True,errors='replace')
        if out.returncode:raise RuntimeError(out.stderr[:500])
        for lib in set(re.findall(r'(?m)^\s*NEEDED\s+(\S+)',out.stdout)):
            if lib.startswith('/'):raise RuntimeError(lib)
            d=LIB/lib
            if not d.is_file():
                if 'opt/firefox/'+lib in files: continue
                d=Path('/usr/lib')/lib
            if d not in paths:todo.add(d)
            put(d)

def write_archive(target):
    for name in list(files):
        for par in Path(name).parents:
            if par!=Path('.') and str(par) not in files:folder(par)
    names=sorted(files,key=lambda k:(k.count('/'),k))
    def emit(f,idx,name,mode,value):
        b=name.encode()+b'\0'
        size=value.stat().st_size if isinstance(value,Path) else len(value)
        header=(idx,mode,0,0,1,EPOCH,size,0,0,0,0,len(b),0)
        f.write(b'070701'+b''.join(b'%08x'%x for x in header)+b)
        f.write(b'\0'*(-(110+len(b))%4))
        if isinstance(value,Path):
            with value.open('rb') as stream:shutil.copyfileobj(stream,f,1024**2)
        else:f.write(value)
        f.write(b'\0'*(-size%4))
    with target.open('wb') as dest:
        p=subprocess.Popen(['zstd','-q','-3','--single-thread','--no-progress','-c'],stdin=subprocess.PIPE,stdout=dest)
        with p.stdin as f:
            for i,name in enumerate(names,1):emit(f,i,name,*files[name])
            emit(f,len(names)+1,'TRAILER!!!',0,b'')
        if p.wait():raise RuntimeError('initramfs compression failed')
    print(len(names),'entries,',target.stat().st_size,'compressed bytes',flush=True)
    Path('out/root.manifest').write_text('\n'.join(names)+'\n')

if __name__=='__main__':
    KVER=sys.argv[1]
    runtime()
    drivers()
    libraries()
    if '--plan' in sys.argv:
        import json
        Path('out/base.json').write_text(json.dumps({k:[m,'path',str(v)] if isinstance(v,Path) else [m,'hex',v.hex()] for k,(m,v) in files.items()}))
    else:write_archive(Path('out/initrd.zst'))
