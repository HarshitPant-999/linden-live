"""Linden's native GTK desktop, running as live with no elevated privileges."""
from pathlib import Path
import os
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango
from engine import Encoder, Library, intent, perform, read_file, status
from localweb import service, PORTS

STYLE = b"""
* { font-family: "DejaVu Sans"; font-size: 14px; color: #18372e; }
window { background: #f5f4eb; }
#rail { background: #123d33; padding: 24px 16px 18px; }
#rail * { color: #eff5e9; }
#rail #brand { font-size: 26px; font-weight: bold; color: #e7f2ad; }
#rail #caption { color: #b0ceb7; font-size: 12px; }
#rail button { background: transparent; border: none; box-shadow: none; padding: 11px 10px; }
#rail button:hover, #rail button.on { background: #2a5649; }
#rail button.on * { color: #e6f6b3; }
#rail #power * { color: #ffddab; }
#content { padding: 22px 28px; }
#title {font-family: "DejaVu Serif"; font-size: 30px; font-weight: bold;}
#caption {font-size: 12px; color: #546b5c;}
#section {font-size: 15px; font-weight: bold;}
#answer { background: #fffef9; border: 1px solid #d8dfd2; border-radius: 14px; padding: 18px; }
#pill { background: #e2ebcf; color: #245238; padding: 7px 12px; border-radius: 16px; font-size: 12px; }
#response { font-size: 15px; }
button, entry { padding: 9px 13px; min-height: 23px; background: #fffef9; border: 1px solid #d0d9cd; border-radius: 9px; box-shadow: none; text-shadow: none; }
button:hover { background: #e3eed8; }
button:focus, entry:focus { border-color: #669864; }
button#primary { background: #1a503e; border-color: #1a503e; }
button#primary * { color: white; }
button#primary:hover { background: #31664f; }
#mark {color: #386f4d; font-size: 19px; font-weight: bold;}
textview text {background: #fffef9;}
"""
H = Gtk.Orientation.HORIZONTAL
V = Gtk.Orientation.VERTICAL

def box(orientation=V, space=10, name=None):
    widget = Gtk.Box(orientation=orientation, spacing=space)
    if name:
        widget.set_name(name)
    return widget

def label(text, name="body", wrap=False):
    item = Gtk.Label(label=text, xalign=0, selectable=wrap)
    item.set_name(name)
    item.set_line_wrap(wrap)
    if wrap:
        item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        item.set_max_width_chars(65)
    return item

def button(title, callback, icon=None, name=""):
    item = Gtk.Button()
    if name:
        item.set_name(name)
    row = box(H, 9)
    if icon:
        row.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON),False,False,0)
    row.pack_start(label(title),True,True,0)
    item.add(row)
    item.connect("clicked",lambda *_:callback())
    return item

def scroll(child):
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.add(child)
    return sw

def pack(parent,child,expand=False):
    parent.pack_start(child,expand,expand,0)
    return child


class Desk(Gtk.Window):
    def __init__(self):
        super().__init__(title="Linden Live")
        self.set_default_size(990,680)
        self.connect("delete-event",self.power)
        css=Gtk.CssProvider()
        css.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.library=Library(Path.home()/"Documents",Encoder())
        self.library.refresh()
        self.hosts=[service(app,self.library) for app in PORTS]
        self.selected=None
        layout=box(H,0)
        self.add(layout)
        side=pack(layout,box(V,5,"rail"))
        side.set_size_request(185,-1)
        pack(side,label("Linden","brand"))
        pack(side,label("LIVE DESKTOP    /    0.1","caption")).set_margin_bottom(18)
        self.tabs={}
        for title,icon,open_page in [
            ("Assistant","system-search-symbolic",self.home),
            ("Library","folder-documents-symbolic",self.documents),
            ("System","preferences-system-symbolic",self.settings)]:
            self.tabs[title]=pack(side,button(title,open_page,icon))
        pack(side,label("APPLICATIONS","caption")).set_margin_top(15)
        for title,icon,cmd in [
            ("Still Reader","accessories-dictionary-symbolic","still"),
            ("Warren","view-list-symbolic","warren"),
            ("Files","folder-symbolic","thunar"),
            ("Terminal","utilities-terminal-symbolic","xfce4-terminal")]:
            pack(side,button(title,lambda cmd=cmd:self.launch(cmd),icon))
        pack(side,box(),True)
        self.clock=pack(side,label("","caption"))
        pack(side,button("Power off",self.power,"system-shutdown-symbolic","power"))
        self.main=pack(layout,box(V,14,"content"),True)
        self.tick()
        GLib.timeout_add_seconds(20,self.tick)
        self.home()
        self.maximize()
        self.show_all()
        GLib.timeout_add(1600,self.ready)

    def tick(self):
        self.clock.set_text(time.strftime('%a %d %b   %H:%M UTC'))
        return True

    def ready(self):
        if self.get_mapped() and self.library.search("trees shade"):
            if os.getuid()!=1000 or not (Path("/usr/bin/linden-session").exists()):
                return False
            print("LINDEN_DESKTOP_READY uid="+str(os.getuid()),flush=True)
            return False
        return True

    def launch(self, app):
        if app in PORTS:
            subprocess.Popen(['/usr/bin/firefox','http://127.0.0.1:'+str(PORTS[app])+'/'])
        elif app in ('thunar','xfce4-terminal'):
            subprocess.Popen(['/usr/bin/'+app])

    def page(self,key,title):
        for widget in self.main.get_children():
            widget.destroy()
        for name,tab in self.tabs.items():
            context=tab.get_style_context()
            (context.add_class if key==name else context.remove_class)("on")
        row=pack(self.main,box(H))
        pack(row,label(title,"title"),True)
        pack(row,label("Offline   ·   RAM only","pill"))
        self.current=key

    def home(self):
        self.page("Assistant","Local assistant")
        pack(self.main,label("Search your files, summarize a document or adjust this session.","caption",True))
        self.output=pack(self.main,box(V,9,"answer"),True)
        self.note=pack(self.output,label("LINDEN    /    ON DEVICE","caption"))
        self.reply=label("What would you like to explore?\n\nI can find passages in Documents and cite the files they came from. System changes always wait for your permission.","response",True)
        self.area=pack(self.output,scroll(self.reply),True)
        self.reply.set_yalign(0)
        quick=pack(self.main,box(H,6))
        for title,query in [("Find shade","How do trees cool a city?"),("Memory","System status"),("Night light","Turn on night light")]:
            pack(quick,button(title,lambda q=query:self.ask(q)))
        row=pack(self.main,box(H,8))
        self.entry=pack(row,Gtk.Entry(),True)
        self.entry.set_placeholder_text("Ask a question or type help")
        self.entry.connect("activate",lambda e:self.ask(e.get_text()))
        pack(row,button("Ask",lambda:self.ask(self.entry.get_text()),name="primary"))
        pack(self.main,label("Potion 8M  ·  English semantic search and extractive answers  ·  No cloud requests","caption",True))
        self.main.show_all()
        self.entry.grab_focus()

    def show_answer(self,q,answer):
        self.note.set_ellipsize(Pango.EllipsizeMode.END)
        self.note.set_text(q[:80])
        self.reply.set_text(answer)
        self.area.get_vadjustment().set_value(0)

    def confirm(self,title,details,accept):
        dlg=Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.NONE,text=title)
        dlg.format_secondary_text(details)
        dlg.add_button("Cancel",Gtk.ResponseType.CANCEL)
        dlg.add_button(accept,Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.CANCEL)
        result=dlg.run()
        dlg.destroy()
        return result==Gtk.ResponseType.OK

    def ask(self,q):
        q=q.strip()[:1200]
        if not q: return
        if self.current!="Assistant":self.home()
        self.entry.set_text("")
        key=intent(q)
        if key:
            answer=perform(key,lambda a:self.confirm(a.label+"?",a.effect+"\n\n"+" ".join(a.argv)+"\n\nOnly this session will change.","Allow once"))
        elif q.lower() in ("help","controls","what can you do?"):
            answer=("Ask about a topic or use Library to summarize a file.\n\nTry these session commands\n\n"
                    "System status\nTurn on night light\nRestore display colours\nKeep the screen awake\nEnable screen saver\nUse left handed mouse\nReset mouse")
        elif re.fullmatch(r".*(?:system status|free memory|available memory|memory usage|uptime|ram usage|system info).*",q.lower()):
            answer=status()
        elif re.match("^(summarize|summarise|summary of) ",q,re.I):
            matches=[n for n in self.library.files if Path(n).stem.lower() in q.lower()]
            answer=self.summary(matches[0]) if len(matches)==1 else "Select a file in Library, then choose Summarize."
        else:
            hits=self.library.search(q)
            answer="\n\n".join(f"{h['text']}\n\n↳  {h['name']}   ·   Passage {h['line']}" for h in hits)
            if not answer:answer="No matching local passage. Try different keywords or add a document in Library. Type help for available actions."
        self.show_answer(q,answer)

    def summary(self,name):
        return name+"\n\n"+"\n\n".join("•  "+t for t in self.library.summary(name))

    def documents(self):
        self.page("Library","Documents")
        row=pack(self.main,box(H))
        self.count=pack(row,label(f"{len(self.library.files)} indexed    ·    TXT, Markdown and PDF","caption"),True)
        pack(row,button("Import",self.import_note))
        pack(row,button("New note",self.new_note))
        pack(row,button("Refresh",self.refresh))
        body=box(V,9)
        pack(self.main,scroll(body),True)
        for name in sorted(self.library.files):
            item=pack(body,box(V,9,"answer"))
            pack(item,label(name,"section",True))
            pack(item,label(self.library.document(name)[:160],"body",True))
            controls=pack(item,box(H,6))
            pack(controls,button("Summarize",lambda n=name:self.summarize(n),name="primary"))
            pack(controls,button("Read text",lambda n=name:self.read(n)))
        if self.library.skipped: pack(body,label("Skipped: "+", ".join(self.library.skipped)[:300],"caption",True))
        pack(self.main,label("Files in Documents are held in memory. Save your work elsewhere before shutting down.","caption",True))
        self.main.show_all()

    def refresh(self):
        self.count.set_text("Updating the index…")
        index_label=self.count
        def complete(task):
            if self.current=="Library" and self.count==index_label:
                if task.exception(): self.count.set_text("Could not read Documents.")
                else:self.documents()
            return False
        self.pool.submit(self.library.refresh).add_done_callback(lambda t:GLib.idle_add(complete,t))

    def summarize(self,name):
        self.home()
        self.show_answer("Key passages",self.summary(name))

    def read(self,name):
        self.home()
        self.show_answer(name,self.library.document(name))

    def import_note(self):
        dlg=Gtk.FileChooserDialog(title="Copy a document into memory",transient_for=self,action=Gtk.FileChooserAction.OPEN)
        dlg.add_button("Cancel",Gtk.ResponseType.CANCEL)
        dlg.add_button("Import",Gtk.ResponseType.OK)
        dlg.set_current_folder("/media/Library" if os.path.ismount("/media/Library") else str(Path.home()))
        filt=Gtk.FileFilter()
        filt.set_name("Text, Markdown and PDF")
        for pattern in ("*.txt","*.md","*.pdf"):
            filt.add_pattern(pattern)
        dlg.add_filter(filt)
        choice=dlg.get_filename() if dlg.run()==Gtk.ResponseType.OK else None
        dlg.destroy()
        if not choice: return
        file=Path(choice)
        try:
            if file.name.startswith(".") or file.suffix.lower() not in (".txt",".md",".pdf"):
                raise ValueError
            data=read_file(file)
            with (self.library.folder/file.name).open("xb") as target:
                target.write(data)
            self.refresh()
        except (OSError,ValueError):
            self.count.set_text("Use a unique name and an 8 MiB or smaller file.")

    def new_note(self):
        dialog=Gtk.Dialog(title="New note",transient_for=self,modal=True)
        dialog.set_default_size(520,380)
        dialog.add_button("Cancel",Gtk.ResponseType.CANCEL)
        dialog.add_button("Save and index",Gtk.ResponseType.OK)
        container=dialog.get_content_area()
        container.set_border_width(16)
        container.set_spacing(10)
        title=pack(container,Gtk.Entry())
        title.set_placeholder_text("Note title")
        editor=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        pack(container,scroll(editor),True)
        err=pack(container,label("Saved in Documents for this session.","caption"))
        dialog.show_all()
        while dialog.run()==Gtk.ResponseType.OK:
            name=re.sub(r"[^\w -]","",title.get_text()).strip()[:64]
            buf=editor.get_buffer()
            text=buf.get_text(*buf.get_bounds(),False)
            if not name or len(text.strip())<12:
                err.set_text("Give the note a title and at least 12 characters of text.")
                continue
            try:
                with (self.library.folder/(name+'.txt')).open('x') as f:f.write(text)
                self.refresh()
                break
            except OSError:
                err.set_text("Choose a different title and try again.")
        dialog.destroy()

    def settings(self):
        self.page("System","Session controls")
        body=pack(self.main,box(V,10,"answer"))
        pack(body,label("Linden Live   ·   Debian 12   ·   amd64","section"))
        pack(body,label(status(),"body",True))
        pack(self.main,label("Review the exact command before allowing any change.","caption",True))
        panel=box(V,10)
        for name,left,right in [("Display colour","Turn on night light","Restore colours"),
                                ("Idle timer","Keep screen awake","Enable screen saver"),
                                ("Pointer","Use left handed mouse","Reset mouse")]:
            pack(panel,label(name,"section"))
            line=pack(panel,box(H))
            for q in [left,right]:
                pack(line,button(q,lambda q=q:self.ask(q)))
        pack(self.main,scroll(panel),True)
        self.main.show_all()

    def power(self,*_):
        if self.confirm("Power off Linden Live?","All documents, settings, reading progress and research trails in this RAM session will be lost.","Power off"):
            Gtk.main_quit()
        return True


if __name__=='__main__':
    desk=Desk()
    Gtk.main()
