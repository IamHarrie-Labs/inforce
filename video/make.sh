set -e
node render.mjs all
python sound.py
ffmpeg -loglevel error -y -framerate 30 -i frames/%05d.jpg -i bed.wav -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -profile:v high -c:a aac -b:a 192k -af loudnorm=I=-15:TP=-1.5:LRA=9 -ar 48000 -movflags +faststart -shortest inforce-film.mp4
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate -of csv=p=0 inforce-film.mp4
