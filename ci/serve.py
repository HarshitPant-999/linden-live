"""Only the built-in fixtures are available to this browser test."""
from pathlib import Path
import signal,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from engine import Encoder, Library
from localweb import PORTS, service
lib=Library(Path('examples'),Encoder())
lib.refresh()
servers=[service(name,lib) for name in PORTS]
signal.pause()
