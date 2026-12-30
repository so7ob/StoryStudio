"use strict";
function mountCrew(p) {
  const box=$("crew");
  if (!box || viewing!==p) return;
  const live=()=>box.isConnected && viewing===p && !$("plan").hidden;
  const phases={
    IDLE:"جاهز للبدء",RUNNING:"قيد التنفيذ",PAUSED:"بانتظار المتابعة",
    UNSUPPORTED:"توقّف التوثيق",HELD:"تعذّر إكمال المهمة",STALE:"تغيّرت الخطة",
    REVIEW:"بانتظار مراجعتك",REVISE:"الناقد يطلب تعديلًا"
  };
  let previous=-1, job, sending=false;
  const btn=(id,label)=>'<button type="button" data-crew="'+id+'">'+label+'</button>';
  const act=(id,label)=>'<button class="main" type="button" data-crew="'+id+'">'+label+'</button>';
  function paint(s){
    job=s;
    if (!s.mode && s.status==="IDLE"){box.hidden=true;return;}
    box.hidden=false;
    if (s.status==="STALE"){
      box.textContent="تغيّرت مراجعة هذه النسخة. أعد التخطيط قبل تسليم جديد للفريق.";return;
    }
    const religious=s.mode==="research", done=s.done||[], running=s.status==="RUNNING";
    let html='<div class="ct"><div><small>مسودة الحكاية　 /　Astra 6.3 Max</small><h2>فريق إنتاج القصة</h2></div><strong>'+phases[s.status]+'</strong></div>';
    if(s.mode==="direction"){
      html+='<p><bdi>A01</bdi> · خطة المخرج محفوظة　·　النسخة '+num(p.version)+
        '　·　'+num(p.info.director.boards.length)+' لوحات</p>';
    }
    if(s.status==="IDLE"){
      html+='<p>'+(religious?
        'يبحث A02 في نصوص الكتب في المكتبة الزيدية. يفتح A03 الموضع مستقلاً ثم يتوقف الفريق لقراءة الدليل معك. تُرسل المادة المتاحة وقت القراءة إلى Astra ولا تُؤرشف الصفحات محليًا.':
        s.mode==="title"?'لم تُبنَ معالجة V7 لهذا العنوان. يمكنك تكليف الكاتب بتخيّل مسودة أصلية من العنوان وحده، أو تعديل الطلب لإضافة الأحداث أولًا.':
        'سيستخدم الكاتب نص هذه الخطة وتوقيتها. يتابع الفريق حتى إعداد نسخة مشاهدة ومراجعة أولية.')+
        ' يستخدم التشغيل حصة حساب ChatGPT. لا يوافق على النشر أو يعتمد الوكيل الأول.</p>';
    }
    html+='<div class="crew-grid">';
    for (const [id,name] of Object.entries(s.roles)){
      const skip=!religious && (id==="A02"||id==="A03");
      const current=id===s.next, complete=done.includes(id);
      const state=skip?"خارج المسار":current&&s.status==="UNSUPPORTED"?"تعذّر الإثبات":
        complete?"اكتمل":current?phases[s.status]:"ينتظر";
      html+='<div class="'+(skip?"skip":current&&!complete?"current":complete?"done":"")+'"><bdi>'+id+'</bdi><small>'+state+'</small><b>'+txt(name)+'</b></div>';
    }
    html+='</div>';
    if(s.events?.length){
      html+='<div class="ct"><b>آخر نشاط</b><small>'+num(s.calls)+' طلبات موثّقة'+(s.attempts>s.calls?'　·　'+num(s.attempts)+' محاولات':'')+(s.scenes?'　·　'+num(s.scenes)+' لوحات':'')+(s.art?'　·　رُسمت '+num(s.art):'')+'</small></div><div class="crew-events">';
      for(const x of s.events.slice(-4).reverse())
        html+='<div><bdi>'+txt(time(x.time))+'</bdi>　'+txt(x.text)+'</div>';
      html+='</div>';
    }
    if(s.ready?.length)html+='<p>حُفظت لوحات الدفعة السليمة　<bdi>'+txt(s.ready.join(" · "))+'</bdi></p>';
    if(s.diagnostics?.length){
      const d=s.diagnostics.at(-1);
      html+='<details class="crew-diagnostic" '+(s.status==="HELD"?"open":"")+'><summary>آخر تشخيص مسجّل　<bdi>'+
        txt(d.agent)+'</bdi> · '+txt(d.name)+'　<bdi>'+txt(d.scene||"")+'</bdi></summary>'+
        '<p>'+txt(d.reason)+(d.host?"　·　الحكواتي "+txt(d.host):"")+'</p>'+
        '<p>المرحلة <bdi>'+txt(d.stage)+'</bdi>　·　الحقل <bdi>'+txt(d.path)+'</bdi>　·　الخطأ <bdi>'+txt(d.code)+'</bdi></p>'+
        '<p>المتوقّع <bdi>'+txt(d.expected)+'</bdi>　·　المستلم <bdi>'+txt(d.actual)+'</bdi></p>'+
        '<p>التصحيح التلقائي '+(d.repairable?"متاح":"متوقف")+'　·　'+txt(d.action)+'</p></details>';
    }
    if(s.blocked)html+='<p class="crew-warn">'+txt(s.blocked)+'</p>';
    if(s.status==="PAUSED" && s.next==="A04" && religious)
      html+='<p>راجع قرار المدقّق في سجل التسليم. طلب الكتابة ينتج مسودة فقط. يلزم اعتماد المصادر وفحص R01 النهائي قبل التسليم.</p>';
    if (s.playable)
      html+='<p><a target="_blank" rel="noopener" href="/watch">مشاهدة المسودة وربط تسجيل الحكواتي ←</a>　<a href="/api/crew/draft" download="StoryStudio-draft.html">حفظ مشغّل القصة دون اتصال</a><br>احفظ المسودة قبل إغلاق الخطة. المعاينة صامتة حتى تختار تسجيلًا. لا يتضمّن فحص A11 مشاهدة الفيديو أو سماع الصوت.</p>';
    if (religious && !running){
      const o=s.opts||{};
      html+='<details><summary>خيارات A02 للبحث أو إعادته</summary><div class="crew-opts">'+
        '<label>مفتاح بحث اختياري<input id="crewTerm" maxlength="120" value="'+txt(o.term)+'" placeholder="يحدده الباحث إن تركته فارغًا"></label>'+
        '<label>رتبة النتيجة<input id="crewRank" type="number" min="1" max="20" value="'+txt(o.rank||1)+'"></label>'+
        '<label>تصنيف العبارة اليدوية<select id="crewScope"><option value="tafsir">التفسير وعلوم القرآن</option><option value="all" '+(o.scope==="all"?"selected":"")+'>كل التصنيفات</option></select></label>'+
        '<label>صفحة مجاورة<select id="crewNear"><option value="">الموضع فقط</option><option value="previous" '+(o.near==="previous"?"selected":"")+'>السابقة</option><option value="next" '+(o.near==="next"?"selected":"")+'>التالية</option></select></label></div>'+
        (s.status!=="IDLE"? btn("restart","بحث جديد بهذه الخيارات"):"")+'</details>';
    }
    html+='<div class="actions">';
    if(s.status==="IDLE")html+=act("start",religious?"بدء البحث مع A02":"بدء كتابة المسودة مع A04");
    if(running)html+=s.pause?"سيتوقف قبل المهمة التالية":btn("pause","توقّف بعد الطلب الجاري");
    if(s.status==="PAUSED"||s.status==="HELD")html+=act("continue","متابعة من "+s.next);
    if(s.status!=="IDLE")html+=btn("inspect","عرض التسليمات والإيصالات");
    html+='</div>';
    const targets=done.slice();
    if((s.status==="HELD" || (s.status==="PAUSED" && s.next==="A08" && s.art)) &&
       !targets.includes(s.next))targets.unshift(s.next);
    if(!running && targets.length){
      html+='<details><summary>إعادة مرحلة ومراجعة ما يتبعها</summary><p>تُحفظ نسخة سابقة ويُعاد العمل من الوكيل المختار. يستهلك ذلك طلبات جديدة.</p>'+
        (s.next==="A08" && s.art ? '<p>إعادة A08 أثناء توقف الرسم تحفظ الدفعات المكتملة وتبدأ بالدفعة غير المكتملة.</p>':'')+
        '<label>ملاحظة للمختص عند إعادة مرحلة من A04 إلى A10<textarea id="crewNote" rows="2" maxlength="1500"></textarea></label>'+
        '<select id="redoCrew">'+targets.map(id=>'<option value="'+id+'">'+id+'　'+txt(s.roles[id])+'</option>').join("")+'</select>'+btn("redo","إعادة المرحلة")+'</details>';
    }
    if(!running && Object.keys(s.editable||{}).length){
      html+='<details><summary>تصحيح مسار في رسم محفوظ</summary><p>اختر رقم الطبقة بحسب ترتيبها في التسليم بدءًا من ١. يُرسل الرسم إلى A08 وتُعاد مراحل النص والمونتاج والنقد بعد التصحيح.</p>'+
        '<label>الرسم<select id="pathScene">'+Object.entries(s.editable).map(([id,count])=>'<option value="'+txt(id)+'">'+txt(id)+' · '+num(count)+' طبقة</option>').join("")+'</select></label>'+
        '<label>رقم الطبقة<input id="pathLayer" type="number" min="1" max="48" value="1"></label>'+
        '<label>موضع العيب<textarea maxlength="1500" id="pathNote"></textarea></label>'+btn("retouch","تصحيح المسار مع A08")+'</details>';
      if(s.playable)html+='<details><summary>ضبط توقيت تفصيل مرسوم</summary>'+
        '<p>يحدّد A10 الأجزاء التي يتأخر كشفها داخل الطبقات المركبة، ثم يعيد A11 المراجعة. يبقى الرسم الأصلي محفوظًا. يحل التعديل محل أي ضبط سابق للمشهد نفسه.</p>'+
        '<label>المشهد<select id="timeScene">'+Object.keys(s.editable).map(id=>'<option>'+txt(id)+'</option>').join("")+'</select></label>'+
        '<label>أرقام الطبقات بالترتيب من ١، افصلها بمسافات<input id="timeLayers" dir="ltr" maxlength="160"></label>'+
        '<label>تفاصيل الكشف وملاحظات المشاهدة<textarea id="timeNote" maxlength="1500"></textarea></label>'+
        btn("timing","ضبط الكشف مع A10")+'</details>';
    }
    html+='<div id="crew-log"></div><p role="status" id="crew-alert"></p>';
    box.innerHTML=html;
  }
  function renderLog(raw){
    const target=$("crew-log");
    target.replaceChildren();
    for(const [id,v] of Object.entries(raw.outputs||{})){
      const d=document.createElement("details"), h=document.createElement("summary");
      h.textContent=id+" · "+job.roles[id];d.append(h);
      if(id==="A02"||id==="A03"||id==="A11")d.open=true;
      if(id==="A04"||id==="A11"){
        for(const x of v.scenes){
          const p=document.createElement("p");
          p.textContent=x.id+"　"+(id==="A04"?x.line||"صمت":x.observation+" "+x.fix);d.append(p);
        }
      }
      if(id==="A02" && v.reading.location.url.startsWith("https://ziydia.com/")){
        const a=document.createElement("a");a.href=v.reading.location.url;
        a.target="_blank";a.rel="noreferrer";a.textContent="فتح الموضع في المكتبة";d.append(a);
      }
      const pre=document.createElement("pre");
      pre.textContent=JSON.stringify(v,null,2);d.append(pre);target.append(d);
    }
    for(const [name,value] of [["دفعات الرسم المحفوظة",raw.art],["تصحيحات المسارات",raw.corrections],["إيصالات الطلبات",raw.calls],["سجل التشخيص",raw.diagnostics]]){
      if(!value?.length) continue;
      const d=document.createElement("details"), h=document.createElement("summary"), log=document.createElement("pre");
      h.textContent=name+" · "+num(value.length);log.textContent=JSON.stringify(value,null,2);
      d.append(h,log);target.append(d);
    }
    const down=document.createElement("button");down.type="button";down.textContent="تنزيل سجل المراجعة JSON";
    down.onclick=()=>{
      const u=URL.createObjectURL(new Blob([JSON.stringify(raw,null,2)],{type:"application/json"}));
      const a=document.createElement("a");a.href=u;a.download=raw.id+"-crew-v"+raw.version+".json";a.click();
      setTimeout(()=>URL.revokeObjectURL(u),2000);
    };
    target.append(down);
  }
  let poll;
  async function refreshCrew(){
    if(!live())return;
    try{
      const s=await request("crew");
      if(!live()||s.id!==p.id||s.version!==p.version||sending)return;
      if(s.revision!==previous || s.pause!==job?.pause){
        const inspecting=$("crew-log")?.hasChildNodes();
        paint(s);previous=s.revision;
        if(inspecting){
          const raw=await request("crew/log");
          if(live()&&raw.id===p.id&&raw.version===p.version)renderLog(raw);
        }
      }
      if(s.status==="RUNNING")poll=setTimeout(refreshCrew,1300);
    } catch(e){
      if(live()){
        const target=$("crew-alert")||box;target.textContent=e.message;
        previous=-1;poll=setTimeout(refreshCrew,3000);
      }
    }
  }
  box.onclick=async ev=>{
    let a=ev.target.closest("button")?.dataset.crew;
    if(!a||sending||!live())return;
    sending=true;clearTimeout(poll);
    try{
      if(a==="inspect"){
        const raw=await request("crew/log");
        if(live()&&raw.id===p.id&&raw.version===p.version)renderLog(raw);
        return;
      }
      const agent=a==="restart"?"A02":$("redoCrew")?.value;
      if(a==="restart")a="redo";
      const timing=a==="timing";
      const numbers=($("timeLayers")?.value||"").replace(/[٠-٩]/g,c=>"٠١٢٣٤٥٦٧٨٩".indexOf(c));
      const s=await request("crew",{action:a,agent,note:$(timing?"timeNote":a==="retouch"?"pathNote":"crewNote")?.value||"",
        scene:$(timing?"timeScene":"pathScene")?.value,layer:Number($("pathLayer")?.value||0),
        layers:timing?numbers.trim().split(/[\s,،]+/).map(Number):undefined,id:p.id,version:p.version,sequence:p.sequence,
        digest:p.digest,revision:job.revision,term:$("crewTerm")?.value||"",
        scope:$("crewScope")?.value||"tafsir",rank:Number($("crewRank")?.value||1),near:$("crewNear")?.value||""});
      if(live()){paint(s);previous=s.revision;}
    } catch(e){if(live())$("crew-alert").textContent=e.message;}
    finally{
      sending=false;
      if(live())poll=setTimeout(refreshCrew,1100);
    }
  };
  refreshCrew();
}
