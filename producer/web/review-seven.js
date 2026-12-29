"use strict";
// No server requests. Blind labels last for this view only. Owner feedback never approves A01.
function studyPlayer7(root, render, end, marks) {
  root.innerHTML=`<canvas width="960" height="540" aria-label="معاينة الرسم الصامت"></canvas>
    <input type="range" min="0" step="1" dir="ltr" value="0" max="${end-1}" aria-label="زمن العرض الصامت">
    <div class="buttons5"><button type="button">تشغيل</button><output dir="ltr"></output>
    ${marks.map(x=>`<button type="button" data-time="${x}">${(x/1000).toFixed(2)}</button>`).join("")}</div>`;
  const canvas=root.querySelector("canvas"), ctx=canvas.getContext("2d");
  const head=root.querySelector("input"), clock=root.querySelector("output"), play=root.querySelector("button");
  let frame, start;
  function draw(ms) {
    head.value=Math.min(ms,end-1);
    clock.textContent=(head.value/1000).toFixed(3)+" / "+(end/1000).toFixed(3);
    ctx.save();
    ctx.clearRect(0,0,960,540);
    render(ctx,Number(head.value));
    ctx.restore();
  }
  function stop() {
    if(frame) cancelAnimationFrame(frame);
    frame=0;
    play.textContent="تشغيل";
  }
  function tick(t) {
    if(!canvas.isConnected) return stop();
    draw(Math.max(0,Math.floor(t-start)));
    if(t-start>=end) return stop();
    frame=requestAnimationFrame(tick);
  }
  head.oninput=()=>{stop();draw(Number(head.value));};
  for(const b of root.querySelectorAll("[data-time]"))
    b.onclick=()=>{stop();draw(Number(b.dataset.time));};
  play.onclick=()=>{
    if(frame) return stop();
    play.textContent="توقّف";
    start=performance.now()-(Number(head.value)>=end-1 ? 0 : Number(head.value));
    frame=requestAnimationFrame(tick);
  };
  draw(0);
  return stop;
}

let stopStudy7=()=>{};
function showStudy7(s) {
  stopStudy7();
  const container=$("study7");
  container.replaceChildren();
  if(!s.study) return;
  container.innerHTML=`<p>اختبار صامت برسوم مبسّطة خاصة بالمثال. اعرضها على مشاهد جديد قبل قراءة المعالجة.</p>
    <div></div><label class="incheck"><input type="checkbox">إظهار الكتابة في توقيتها أسفل الرسم</label>
    <canvas class="text7" width="960" height="150" hidden aria-label="العبارة المتزامنة"></canvas>
    <label>ماذا حدث وما الدليل الذي رأيته؟<textarea rows="2"></textarea></label>
    <details><summary>قارن استنتاجك بقصد المخرج</summary>
    ${s.boards.map(b=>`<p>${txt(b.id)} · ${txt(b.silent_read)}</p>`).join("")}</details>
    <small>الملاحظات مؤقتة في الصفحة. لا تسجّل اعتمادًا.</small>`;
  const toggle=container.querySelector('input[type="checkbox"]');
  const subtitle=container.querySelector(".text7"), pen=subtitle.getContext("2d");
  const moments=[];
  for(const b of s.boards) {
    let text="", style={};
    for(const m of b.moments) {
      text=m.caption==="append"?text+" "+m.text:m.caption==="hold"?text:m.text;
      if(m.caption!=="hold" || m.bold || m.break_before) style=m;
      moments.push({text,style,to:m.to});
    }
  }
  let current;
  function showText() {
    subtitle.hidden=!toggle.checked;
    if(subtitle.hidden || !current) return;
    pen.fillStyle="#fff9eb"; pen.fillRect(0,0,960,150);
    textLayer5(pen,current.text,[22,4,916,142],42,"#173f40",current.style);
  }
  toggle.onchange=showText;
  stopStudy7=studyPlayer7(container.querySelector("div"),(ctx,ms)=>{
    drawStudy7(ctx,s.study,ms);
    const line=moments.find(m=>ms<m.to);
    if(line!==current) { current=line; showText(); }
  },moments.at(-1).to,s.boards.map(b=>b.moments[0].from));
}

function compareDrawings7(result, parent) {
  if(!result?.snapshots?.length) return ()=>{};
  const pair=result.snapshots.length>1?[0,result.snapshots.length-1]:[0];
  if(crypto.getRandomValues(new Uint8Array(1))[0]%2) pair.reverse();
  const shots=pair.map(i=>result.snapshots[i].shots);
  const schedules=shots.map(rows=>{
    let time=0, cuts=[];
    for(const row of rows) for(const m of row.moments) {
      if(m.transition==="cut") cuts.push(time);
      time+=m.ms;
    }
    return {cuts,time};
  });
  const root=document.createElement("details");
  root.className="wMore study7";
  parent.append(root);
  const files=result.snapshots.map((_,i)=>pair.includes(i)?
    `<label>رسوم النسخة ${num(i+1)} · ${num(result.rounds[i].metrics.drawings)} ملفات بالترتيب
      <input type="file" accept="image/png,image/jpeg,image/webp" multiple data-index="${i}"></label>`:"").join("");
  root.innerHTML=`<summary>اختبار الرسوم دون كلام أو كتابة</summary>
    <p>جهّز صورة لكل قطع بالترتيب مثل 001.png و002.png. استخدم رسومًا خالية من الكلمات. تبقى الصور محلية في المتصفح. يتغير ترتيب العرض عشوائيًا عند فتح الخطة.</p>
    <div>${files}<button type="button">بدء عرض الرسوم</button><p role="status"></p></div>
    <section hidden><div class="buttons5"></div><div></div>
    <label>ما الذي فهمه المشاهد من كل معالجة؟<textarea rows="3"></textarea></label>
    <details><summary>كشف الترتيب بعد تدوين الرأي</summary>
      ${pair.map((v,j)=>`<p>${j?"ب":"أ"} · النسخة ${num(v+1)}</p>`).join("")}
      <p>ملاحظات مؤقتة. انقل ما ترغب في الاحتفاظ به إلى ملاحظات الخطة.</p></details></section>`;
  const form=root.querySelector("div"), status=form.querySelector("[role=status]"), stage=root.querySelector("section");
  const buttons=stage.firstElementChild;
  let graphics=[], stop=()=>{}, alive=true;
  function clear() {
    stop();
    for(const set of graphics) for(const img of set) img.close();
    graphics=[];
  }
  function open(j) {
    stop();
    const set=graphics[j], {cuts,time}=schedules[j];
    stop=studyPlayer7(buttons.nextElementSibling,(ctx,ms)=>{
      const img=set[cuts.filter(x=>x<=ms).length-1];
      const k=Math.min(960/img.width,540/img.height);
      ctx.drawImage(img,(960-img.width*k)/2,(540-img.height*k)/2,img.width*k,img.height*k);
    },time,cuts.slice(0,12));
    [...buttons.children].forEach((b,i)=>b.disabled=i===j);
  }
  pair.forEach((_,j)=>{
    const button=document.createElement("button");
    button.type="button";
    button.textContent=j?"العرض ب":"العرض أ";
    button.onclick=()=>open(j);
    buttons.append(button);
  });
  form.querySelector("button").onclick=async function(){
    this.disabled=true;
    status.textContent="جارٍ فحص الرسوم";
    clear();
    try {
      for(const i of pair) {
        const files=[...form.querySelector('[data-index="'+i+'"]').files].sort((a,b)=>a.name.localeCompare(b.name,"en",{numeric:true}));
        if(files.length!==result.rounds[i].metrics.drawings) throw Error();
        const set=[];
        graphics.push(set);
        for(const file of files) {
          if(!/^image\/(png|jpeg|webp)$/.test(file.type)) throw Error();
          const img=await createImageBitmap(file,{resizeWidth:640});
          if(!alive) { img.close();return; }
          set.push(img);
        }
      }
      form.hidden=true;
      stage.hidden=false;
      open(0);
    } catch {
      clear();
      status.textContent="راجع ترتيب الصور ونوعها وعددها لكل نسخة.";
    } finally { this.disabled=false; }
  };
  return ()=>{alive=false;clear();};
}
