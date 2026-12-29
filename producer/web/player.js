"use strict";
(async () => {
  const el = id => document.getElementById(id);
  let film;
  if (el("draft")) film = JSON.parse(el("draft").textContent);
  else {
    const response = await fetch("/api/crew/film", {cache:"no-store"});
    film = await response.json();
    if (!response.ok) throw Error(film.error);
  }
  const list = film.scenes, screen = el("screen"), g = screen.getContext("2d");
  const scrub = el("scrub"), note = el("notice");
  const audio = new Audio();
  let t=0, anchor=0, playing=false, raf=0, recorder=null, voiceURL=null;
  let ctx, destination, audioReady=false, last=-1, aborted=false;
  const fmt = ms => (ms/1000).toFixed(2);
  el("filmTitle").textContent=film.title;
  scrub.max=film.duration;
  const paths=list.map(x=>x.art.layers.map(layer=>new Path2D(layer.path)));
  const pos = ms => ms>=film.duration ? list.length-1 : list.findIndex(x=>x.end>ms);
  function bubble(cue, side) {
    if (!cue || !cue.text || !el("captions").checked) return;
    const words = cue.text.split(/\s+/u);
    let size=30, lines, width;
    const font=()=>{g.font="bold "+size+"px Story, Tahoma, sans-serif";};
    do {
      font(); lines=[""];
      for (const w of words) {
        const next=(lines.at(-1)+" "+w).trim();
        if (g.measureText(next).width>835 && lines.at(-1)) lines.push(w);
        else lines[lines.length-1]=next;
      }
      width=Math.max(...lines.map(line=>g.measureText(line).width));
      if ((lines.length<=2 && width<=835) || size<=16) break;
      size-=2;
    } while(true);
    const w=Math.min(900,width+52), h=lines.length*size*1.48+16;
    const x=side==="يسار"?27:side==="يمين"?933-w:480-w/2, y=525-h;
    g.fillStyle="#fffdf8"; g.strokeStyle="#142f34";g.lineWidth=3;
    g.beginPath();g.roundRect(x,y,w,h,Math.min(25,h/2));g.fill();g.stroke();
    g.direction="rtl";g.textAlign="center";g.textBaseline="middle";g.fillStyle="#142f34";
    lines.forEach((line,i)=>{
      const mid=y+9+(i+0.5)*size*1.48;
      g.fillText(line,x+w/2,mid,w-28);
      const mark=cue.highlight, p=mark?line.indexOf(mark):-1;
      if (p>=0 && width<=835) {
        const right=x+w/2+g.measureText(line).width/2-g.measureText(line.slice(0,p)).width;
        g.fillStyle="#b77225";g.fillRect(right-g.measureText(mark).width,mid+size*.6,g.measureText(mark).width,2);
        g.fillStyle="#142f34";
      }
    });
  }
  function draw(ms) {
    t=Math.max(0,Math.min(film.duration,Math.round(ms)));
    const j=pos(t), row=list[j], at=Math.min(t,film.duration-1)-row.start;
    g.setTransform(2,0,0,2,0,0);
    g.fillStyle=row.art.background;g.fillRect(0,0,960,540);
    row.art.layers.forEach((l,i)=>{
      if (l.start_ms>at || (l.end_ms && l.end_ms<=at)) return;
      const p=paths[j][i];
      if (l.fill!=="none"){g.fillStyle=l.fill;g.fill(p);}
      if (l.stroke!=="none"&&l.width){g.lineWidth=l.width;g.lineJoin="round";g.strokeStyle=l.stroke;g.stroke(p);}
    });
    if (row.transition==="fade" && j && at<150){
      g.fillStyle="rgba(14,29,36,"+((150-at)/150)+")";g.fillRect(0,0,960,540);
    }
    const cue=row.lettering.cues.find(x=>x.start<=at&&at<x.end);
    bubble(cue,row.lettering.position);
    scrub.value=t;
    el("time").textContent=row.id+"   "+fmt(t)+" / "+fmt(film.duration);
    const text=el("captions").checked ? (cue?.text||"وقفة"):"";
    if (el("cue").textContent!==text) el("cue").textContent=text;
    if(last!==j){
      el("description").textContent=row.art.description;last=j;
    }
  }
  function halt() {
    playing=false;audio.pause();cancelAnimationFrame(raf);
    el("play").textContent="تشغيل";
    if (recorder?.state==="recording") recorder.stop();
  }
  function seek(ms){
    if (recorder) return;
    halt();draw(ms);
    if (audioReady) audio.currentTime=t/1000;
  }
  function tick(now){
    if (!playing) return;
    draw(audioReady && !audio.ended ? audio.currentTime*1000 : now-anchor);
    if(t>=film.duration) halt();else raf=requestAnimationFrame(tick);
  }
  async function play(){
    if (t>=film.duration) draw(0);
    if (audioReady) {
      audio.currentTime=t/1000;
      if(ctx) await ctx.resume();
      await audio.play();
    }
    anchor=performance.now()-t;playing=true;
    el("play").textContent="إيقاف مؤقت";raf=requestAnimationFrame(tick);
  }
  el("play").onclick=()=>playing?halt():play().catch(()=>{note.textContent="تعذّر تشغيل الصوت المختار.";});
  scrub.oninput=()=>seek(+scrub.value);
  el("captions").onchange=()=>draw(t);
  el("back").onclick=()=>seek(list[Math.max(0,pos(t)-1)].start);
  el("forward").onclick=()=>seek(list[Math.min(list.length-1,pos(t)+1)].start);
  el("voice").onchange=()=>{
    seek(0);audioReady=false;
    if(voiceURL) URL.revokeObjectURL(voiceURL);
    const file=el("voice").files[0];
    if(!file){note.textContent="معاينة صامتة.";return;}
    voiceURL=URL.createObjectURL(file);
    audio.onloadedmetadata=()=>{
      audioReady=Number.isFinite(audio.duration) && Math.abs(audio.duration*1000-film.duration)<=250;
      note.textContent=audioReady?"رُبط التسجيل. راجع مطابقة الكلمات بنفسك.":"مدة الملف لا تطابق "+fmt(film.duration)+" ثانية. بقيت المعاينة صامتة.";
    };
    audio.onerror=()=>{audioReady=false;note.textContent="ملف الصوت غير صالح.";};
    audio.src=voiceURL;
  };
  for(const row of list){
    const p=document.createElement("p"),b=document.createElement("button");
    b.textContent=row.id+" · "+fmt(row.start);b.onclick=()=>seek(row.start);
    p.append(b, " "+(row.line||"صمت")+" — "+row.direction);
    for(const fx of row.effects) p.append(" · "+fx.sound+" "+fmt(row.start+fx.at_ms));
    el("outline").append(p);
  }
  const lock=value=>["play","scrub","back","forward","captions","record","voice"].forEach(k=>el(k).disabled=value);
  document.addEventListener("visibilitychange",()=>{
    if(document.hidden && recorder){aborted=true; halt();}
  });
  el("record").onclick=async()=>{
    if(recorder)return;
    seek(0);lock(true);aborted=false;
    let stream;
    const cleanup=()=>{
      stream?.getVideoTracks().forEach(x=>x.stop());
      recorder=null; lock(false);
    };
    try{
      const type=["video/webm;codecs=vp9,opus","video/webm","video/mp4"].find(m=>MediaRecorder.isTypeSupported(m));
      if(!type) throw Error();
      stream=screen.captureStream(25);
      if(audioReady){
        if (!ctx) {
          ctx=new AudioContext();
          destination=ctx.createMediaStreamDestination();
          const source=ctx.createMediaElementSource(audio);
          source.connect(destination);source.connect(ctx.destination);
        }
        await ctx.resume();
        stream.addTrack(destination.stream.getAudioTracks()[0]);
      }
      const chunks=[];
      recorder=new MediaRecorder(stream,{mimeType:type,videoBitsPerSecond:5000000});
      recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
      recorder.onerror=()=>{aborted=true;halt();};
      recorder.onstop=()=>{
        if(!aborted && chunks.length && t===film.duration){
          const url=URL.createObjectURL(new Blob(chunks,{type}));
          const a=document.createElement("a");a.href=url;
          a.download="StoryStudio-draft."+(type.includes("mp4")?"mp4":"webm");a.click();
          setTimeout(()=>URL.revokeObjectURL(url),60000);
          note.textContent="انتهى تسجيل نسخة المراجعة. افحص الفيديو والصوت قبل أي استخدام.";
        } else note.textContent="انقطع التسجيل. أعد المحاولة مع إبقاء الصفحة ظاهرة.";
        cleanup();
      };
      recorder.start(1000);draw(0);
      note.textContent=audioReady?"يجري التسجيل مع الصوت المحلي…":"يجري التسجيل دون صوت…";
      await play();
    }catch(e){
      aborted=true;halt();
      if (!recorder)cleanup();
      else if(recorder.state==="inactive")cleanup();
      note.textContent="تعذّر التسجيل في هذا المتصفح. تظل المشاهدة متاحة.";
    }
  };
  draw(0);document.fonts.ready.then(()=>draw(t));
})().catch(e=>{document.getElementById("filmTitle").textContent=e.message;});
