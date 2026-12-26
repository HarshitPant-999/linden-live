"""Boot an ISO in a diskless, disconnected QEMU VM and wait for the GTK signal."""
from pathlib import Path
import argparse, os, socket, subprocess, tempfile, time

p=argparse.ArgumentParser()
p.add_argument('--uefi', action='store_true')
args=p.parse_args()
mode='uefi' if args.uefi else 'bios'
out=Path('out')
log=out/f'{mode}-serial.log'
log.unlink(missing_ok=True)
with tempfile.TemporaryDirectory() as temp:
    sock=temp+'/control'
    cmd=['qemu-system-x86_64','-machine','pc,accel=tcg','-cpu','max','-smp','2','-m','3072',
         '-boot','d','-cdrom',str(out/'linden-live-amd64.iso'),'-nic','none','-no-reboot',
         '-display','none','-vga','std','-serial','file:'+str(log),
         '-monitor','unix:'+sock+',server=on,wait=off']
    if args.uefi:
        ovmf=Path('/usr/share/OVMF')
        pair=next((t for t in ['_4M',''] if (ovmf/f'OVMF_CODE{t}.fd').exists() and (ovmf/f'OVMF_VARS{t}.fd').exists()),None)
        if pair is None:raise FileNotFoundError('Install OVMF')
        var=Path(temp)/'vars.fd'
        var.write_bytes((ovmf/f'OVMF_VARS{pair}.fd').read_bytes())
        cmd+=['-drive','if=pflash,format=raw,unit=0,readonly=on,file='+str(ovmf/f'OVMF_CODE{pair}.fd'),
              '-drive','if=pflash,format=raw,unit=1,file='+str(var)]
    vm=subprocess.Popen(cmd)
    try:
        deadline=time.monotonic()+330
        while time.monotonic()<deadline and vm.poll() is None:
            if log.exists() and b'LINDEN_DESKTOP_READY uid=1000' in log.read_bytes():
                print(mode,'booted the unprivileged native desktop and loaded the embedding model.')
                time.sleep(2)
                with socket.socket(socket.AF_UNIX) as s:
                    s.settimeout(5)
                    s.connect(sock)
                    s.recv(4096)
                    s.sendall(f'screendump {out.absolute()}/{mode}.ppm\n'.encode())
                    time.sleep(2)
                assert (out/f'{mode}.ppm').stat().st_size>10000
                break
            time.sleep(2)
        else:
            if log.exists():print(log.read_text(errors='replace')[-4500:])
            raise SystemExit(mode+' did not reach the desktop')
    finally:
        vm.terminate()
        try:vm.wait(timeout=5)
        except subprocess.TimeoutExpired:vm.kill();vm.wait()
