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
  let encoding=false, ctx, destination, audioReady=false, last=-1, aborted=false;
  const fmt = ms => (ms/1000).toFixed(2);
  el("filmTitle").textContent=film.title;
  scrub.max=film.duration;
  const paths=list.map(x=>x.art.layers.map(layer=>new Path2D(layer.path)));
  const initial=list.map(x=>x.art.layers.map(l=>l.initial_path?new Path2D(l.initial_path):null));
  const pos = ms => ms>=film.duration ? list.length-1 : list.findIndex(x=>x.end>ms);
  function bubble(cue, side) {
    if (!cue || !cue.text || !el("captions").checked) return;
    const words = cue.text.split(/\s+/u);
    const split = cue.break_before ? words.indexOf(cue.break_before) : -1;
    let size=30, lines, width;
    const font=()=>{g.font="bold "+size+"px Story, Tahoma, sans-serif";};
    do {
      font(); lines=[""];
      for (const [i,w] of words.entries()) {
        if(i===split && i>0) lines.push("");
        const next=(lines.at(-1)+" "+w).trim();
        if (g.measureText(next).width>835 && lines.at(-1)) lines.push(w);
        else lines[lines.length-1]=next;
      }
      width=Math.max(...lines.map(line=>g.measureText(line).width));
      if ((lines.length<=2 && lines.length*size*1.48+16<=94 && width<=835) || size<=16) break;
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
      const p=initial[j][i] && at<l.reveal_ms ? initial[j][i] : paths[j][i];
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
    if (recorder||encoding) return;
    halt();draw(ms);
    if (audioReady) audio.currentTime=t/1000;
  }
  function tick(now){
    if (!playing) return;
    draw(audioReady && !audio.ended ? audio.currentTime*1000 : now-anchor);
    if(t>=film.duration) {
      if(recorder?.state==="recording"){
        // Stopping during the final draw can discard the pending canvas capture.
        const current=recorder;
        current.stream.getVideoTracks()[0]?.requestFrame?.();
        playing=false;
        setTimeout(()=>{if(recorder===current)halt();},80);
      } else halt();
    } else raf=requestAnimationFrame(tick);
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
  // Silent exports use the story clock. Real-time canvas capture may drop a
  // short gesture or the closing shot when a software encoder falls behind.
  async function silentWebM(config){
    const bytes=(n,length)=>{
      const out=new Uint8Array(length);
      for(let i=length-1;i>=0;i--){out[i]=n%256;n=Math.floor(n/256);}
      if(n)throw Error();
      return out;
    };
    const uint=n=>bytes(n,Math.max(1,Math.ceil(Math.log2(n+1)/8)));
    const element=(id,...data)=>{
      const body=new Blob(data);
      let n=1;
      while(body.size>=2**(7*n)-1)n++;
      return new Blob([uint(id),bytes(2**(7*n)+body.size,n),body]);
    };
    const number=(id,v)=>element(id,uint(v));
    const header=element(0x1a45dfa3,number(0x4286,1),number(0x42f7,1),number(0x42f2,4),
      number(0x42f3,8),element(0x4282,"webm"),number(0x4287,2),number(0x4285,2));
    const duration=new DataView(new ArrayBuffer(8));
    duration.setFloat64(0,film.duration);
    const info=element(0x1549a966,number(0x2ad7b1,1000000),element(0x4489,duration),
      element(0x4d80,"StoryStudio"),element(0x5741,"StoryStudio"));
    const tracks=element(0x1654ae6b,element(0xae,number(0xd7,1),number(0x73c5,1),
      number(0x83,1),number(0x9c,0),element(0x86,"V_VP8"),number(0x23e383,40000000),
      element(0xe0,number(0xb0,screen.width),number(0xba,screen.height))));
    const clusters=[];
    let blocks=[], start=0, count=0, failed=false;
    const closeCluster=()=>{
      if(blocks.length)clusters.push(element(0x1f43b675,number(0xe7,start),...blocks));
      blocks=[];
    };
    const encoder=new VideoEncoder({
      error:()=>{failed=true;},
      output:chunk=>{
        const key=chunk.type==="key", ms=chunk.timestamp/1000;
        if(ms!==count*40 || (!count&&!key) || (!key&&ms-start>32767)){failed=true;return;}
        if(key){closeCluster();start=ms;}
        const packet=new Uint8Array(chunk.byteLength);
        chunk.copyTo(packet);
        // SimpleBlock with track one and a signed millisecond offset.
        blocks.push(element(0xa3,bytes(0x81,1),bytes(ms-start,2),bytes(key?0x80:0,1),packet));
        count++;
      }
    });
    try{
      encoder.configure(config);
      for(let ms=0;ms<film.duration;ms+=40){
        if(aborted || failed)throw Error();
        draw(ms);
        const frame=new VideoFrame(screen,{timestamp:ms*1000,duration:Math.min(40,film.duration-ms)*1000});
        try{encoder.encode(frame,{keyFrame:ms%2000===0});}finally{frame.close();}
        if(encoder.encodeQueueSize>=8)await encoder.flush();
        if(ms%400===0)await new Promise(resolve=>setTimeout(resolve,0));
      }
      await encoder.flush();
      if(failed || aborted || count!==Math.ceil(film.duration/40))throw Error();
      closeCluster();draw(film.duration);
      return new Blob([header,element(0x18538067,info,tracks,...clusters)],{type:"video/webm"});
    }finally{if(encoder.state!=="closed")encoder.close();}
  }
  function downloadVideo(blob){
    const url=URL.createObjectURL(blob);
    const a=document.createElement("a");a.href=url;
    a.download="StoryStudio-draft."+(blob.type.includes("mp4")?"mp4":"webm");a.click();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }
  const lock=value=>["play","scrub","back","forward","captions","record","voice"].forEach(k=>el(k).disabled=value);
  document.addEventListener("visibilitychange",()=>{
    if(document.hidden && (recorder||encoding)){aborted=true; halt();}
  });
  el("record").onclick=async()=>{
    if(recorder||encoding)return;
    seek(0);lock(true);aborted=false;
    let stream;
    const cleanup=()=>{
      stream?.getVideoTracks().forEach(x=>x.stop());
      recorder=null; lock(false);
    };
    try{
      const config={codec:"vp8",width:screen.width,height:screen.height,framerate:25,
                    bitrate:5000000,latencyMode:"quality"};
      if(!audioReady && window.VideoEncoder && window.VideoFrame &&
          (await VideoEncoder.isConfigSupported(config)).supported){
        encoding=true;
        note.textContent="يجري ترميز الفيديو الصامت إطارًا بإطار…";
        try{
          downloadVideo(await silentWebM(config));
          note.textContent="اكتمل تسجيل نسخة المراجعة الصامتة.";
        }finally{encoding=false;cleanup();}
        return;
      }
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
          downloadVideo(new Blob(chunks,{type}));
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
  await document.fonts.load("bold 30px Story", "حكاية");
  draw(0);
})().catch(e=>{document.getElementById("filmTitle").textContent=e.message;});
