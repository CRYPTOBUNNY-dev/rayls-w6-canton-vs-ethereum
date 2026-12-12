
import subprocess, time, os
A='/workspace/rayls-w6-canton-vs-ethereum/assets'
D=':47'
for f in ['/tmp/real_run_done','/tmp/rec_raw.mp4']:
    if os.path.exists(f): os.remove(f)
env=dict(os.environ, DISPLAY=D)
xv=subprocess.Popen(['Xvfb',D,'-screen','0','1280x720x24','-ac','-noreset'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.5)
term=subprocess.Popen(['xfce4-terminal','--disable-server','--hide-menubar','--hide-toolbar','--hide-scrollbar','--hide-borders','--geometry=200x60+0+0','--maximize','--font=JetBrains Mono 13','-x','bash',A+'/real_run.sh'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(0.15)
grab=['-f','x11grab','-draw_mouse','0','-video_size','1280x720']
ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error']+grab+['-framerate','30','-i',D,'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','/tmp/rec_raw.mp4'],stdin=subprocess.PIPE)
t0=time.time()
while not os.path.exists('/tmp/real_run_done') and time.time()-t0<60: time.sleep(0.1)
tdone=time.time()-t0
time.sleep(3.2)
subprocess.run(['ffmpeg','-y','-loglevel','error']+grab+['-i',D,'-frames:v','1',A+'/real-verify-screenshot.png'])
ff.communicate(b'q'); time.sleep(0.5)
term.terminate(); xv.terminate()
print('done flag at', round(tdone,2))

