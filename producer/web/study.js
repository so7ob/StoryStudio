/* Thumbnail boards for the silent comprehension test. Local score in milliseconds. */
function drawStudy7(ctx, key, ms) {
  const c=ctx, t=Math.max(0,Number(ms)||0), pi=Math.PI;
  const ink='#30262b', cream='#fff0ce', gold='#e5a044', wood='#975439', red='#b12935',
        leaf='#227667', plum='#794581', blue='#365c87', skin='#d99461', dark='#994f3e';
  const ease=(a,b,x=t)=>{let u=Math.min(1,Math.max(0,(x-a)/(b-a))); return u*u*(3-2*u)};
  c.save(); c.lineCap='round'; c.lineJoin='round';
  function place(x,y,s=1,rot=0,sy=s){c.save();c.translate(x,y);c.rotate(rot);c.scale(s,sy)}
  function end(){c.restore()}
  function render(q,f,k,w){if(f){c.fillStyle=f;c.fill(q)} if(k){c.strokeStyle=k;c.lineWidth=w;c.stroke(q)}}
  function path(d,f,k=ink,w=4){render(new Path2D(d),f,k,w)}
  function line(d,k=ink,w=4){path(d,null,k,w)}
  function ellipse(x,y,a,b,f,k=ink,w=4,r=0){let q=new Path2D();q.ellipse(x,y,a,b,r,0,2*pi);render(q,f,k,w)}
  function box(x,y,w,h,f,k=null,l=4,r=0){let q=new Path2D();if(r&&q.roundRect)q.roundRect(x,y,w,h,r);else q.rect(x,y,w,h);render(q,f,k,l)}
  function grad(y,y2,...colors){let g=c.createLinearGradient(0,y,0,y2);colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v));return g}
  function band(y,col=cream,bg=wood){
    box(-10,y-16,980,32,bg); box(-10,y-15,980,2,col);box(-10,y+13,980,2,col);
    for(let x=-20;x<980;x+=48){place(x,y);path('M-19 0L0 -10L19 0L0 10Z',null,col,2);ellipse(0,0,4,4,col,null);end()}
  }
  function wall(){
    box(0,0,960,540,grad(0,540,'#f3d4a3','#ffe9c1','#e3b47e'));
    band(21);
    for (let j=0;j<5;j++)for(let i=0;i<8;i++)box(i*144-70*(j%2),j*93+68,122,3,'#98573b1a');
  }
  function table(y,col='#b7754c'){
    box(-5,y,970,550,col,ink,6);
    for (let i=0;i<6;i++) {
      let h=y+95*i;
      if(i)line('M0 '+h+'H960','#753f33',3);
      for(let j=0;j<4;j++){
        place(j*286-60*(i%2),h+18+j%2*20);
        line('M0 6Q88 -3 218 3M12 35Q57 24 109 33T238 37','#75412f61',2);end()
      }
    }
  }
  function sleeve(x,y,col,s=1,a=0){
    place(x,y,s,a);
    path('M0 -56L771 -88V92L0 56Q-15 0 0 -56Z',col);
    path('M12 -56L42 -60L42 60L12 56Z',null,cream,3);
    for(let i=-39;i<53;i+=26){place(27,i);path('M-9 0L0 -9L9 0L0 9Z',cream,null);end()}
    end()
  }
  function woman(x,y,s,flip,color,angle=0,alert=0){
    place(x,y,s*(flip?-1:1),angle,s);
    path('M-109 220Q-113 123 -79 67Q-101 -39 -57 -85Q20 -148 80 -73Q107 -30 80 39L130 198Z',color);
    path('M-60 43Q-109 -32 -48 -73Q10 -116 66 -55Q93 -17 68 55Z','#382633');
    path('M-58 -32Q-29 -26 12 -72Q10 -38 56 -32Q68 -24 58 10Q51 70 3 70Q-39 70 -55 25Z',skin);
    path('M-58 -31Q-38 -15 -38 12Q-28 55 8 68Q-44 69 -58 18Z','#bb714d',null);
    for(let i of [-22,36]){
      ellipse(i,-4,11,10+alert,cream,ink,2);ellipse(i+3,-3,5,7+alert/2,ink,null);ellipse(i+5,-6,1.8,2,cream,null);
      place(i,-23-alert);line('M-12 4Q0 -3 12 1',ink,4);end()
    }
    line('M11 1L16 16L8 18',dark,3);
    line(alert?'M-6 40Q6 31 22 40':'M-7 36Q8 44 22 36',ink,3);
    path('M-75 9Q-35 100 70 38Q42 83 -45 108L81 147Q2 157 -76 111Z',color);
    line('M-76 32Q-24 116 72 49M-65 109L54 151',cream,4);
    line('M-91 7Q-89 -96 2 -101',cream,3);end()
  }
  function palm(x,y,col,s=1,a=0){
    place(x,y,s,a);
    path('M160 -66Q116 -68 75 -106Q22 -146 -30 -154Q-56 -154 -58 -133Q-59 -115 -15 -92L-127 -100Q-168 -99 -163 -67Q-161 -59 -151 -54L-189 -53Q-221 -48 -211 -20Q-205 -6 -185 -6L-169 -5Q-203 -4 -196 24Q-192 40 -161 40L-122 42Q-157 48 -148 70Q-141 86 -109 87L48 96Q100 99 157 64L191 56L191 -65Z',skin);
    line('M-149 -54L-66 -51M-176 -5L-73 -3M-121 42L-69 44M-14 -92Q40 -78 52 -45M90 -76Q119 -4 103 45M-76 65Q-15 82 60 65',dark,3);
    path('M-144 66Q-12 96 74 73L151 48L163 62L70 96L-109 84Q-142 85 -144 66Z','#ae6045',null);
    sleeve(143,0,col);end()
  }
  function fist(x,y,col,s=1){
    place(x,y,s);
    path('M139 -65Q76 -113 -34 -74L-87 -41L-76 64Q-26 129 128 64L190 60V-65Z',skin);
    for(let i=0;i<4;i++){
      let xx=-104+i*48,yy=[-71,-82,-78,-63][i];
      box(xx,yy,58,134-i*5,skin,ink,4,26);line('M'+(xx+11)+' '+(yy+33)+'l25 -3',dark,3)
    }
    path('M126 -53Q110 -17 66 -23L-13 -19Q-62 -10 -57 17Q-52 38 -16 38L52 35Q96 69 139 48',skin);
    line('M-40 -7Q-2 -13 -9 23Q-22 31 -44 22',dark,3);
    sleeve(133,0,col);end()
  }
  function pointing(x,y,col,s=1,a=0,mirror=false){
    place(x,y,s,a,mirror?-s:s);
    path('M249 -43Q205 -104 167 -86L117 -58Q90 -45 105 -26L19 -22Q-9 -21 1 1Q6 12 24 14L112 20Q101 38 122 50Q118 72 147 73Q157 96 199 83L256 55L283 -45Z',skin);
    line('M108 -25L166 -28M112 20L158 15M122 50L157 42M147 73L170 64M16 -15Q44 -19 40 6H18',dark,3);
    sleeve(242,2,col,.92);end()
  }
  function gleam(x,y,s=1){
    place(x,y,s);path('M0 -29L5 -5L26 0L5 6L0 28L-5 6L-23 0L-5 -5Z','#fff4cb',null);end()
  }
  function sound(){
    function arch(x,y,s){
      place(x,y,s);
      path('M-150 204V-22A150 150 0 0 1 150 -22V204Z',wood,ink,6);
      path('M-128 184V-22A128 128 0 0 1 128 -22V184Z','#274b4b');
      for(let i=-2;i<=2;i++){
        place(0,-20,1,i*.57);line('M0 0V-128',cream,7);end()
      }
      box(-139,-21,278,18,wood,ink,4);
      box(-160,177,320,30,wood,ink,4,5);end()
    }
    function bell(x,y,s,rot,ring,lag=0){
      place(x,y,s);line('M0 -171V0',ink,9);
      ellipse(0,0,17,22,gold,ink,5);ellipse(0,0,7,12,'#423632',ink,3);
      c.rotate(rot);
      path('M-97 166C-65 131 -86 19 -14 18L14 18C86 19 65 131 97 166Z',grad(26,183,'#f3b541','#ffcf62','#c57527'),ink,6);
      path('M-80 146Q-67 129 -64 88Q-54 47 -31 33L-10 32Q-42 59 -43 132Z','#ffe599',null);
      path('M46 37Q56 111 31 141L76 147Q69 71 46 37Z','#aa5425',null);
      line('M-52 42Q0 32 52 42M-74 125Q0 111 74 125','#77361b',4);
      box(-107,151,214,29,'#ffc457',ink,5,14);
      ellipse(0,180,101,17,'#714027',ink,5);
      line('M0 181L'+lag+' 208',ink,11);
      ellipse(lag,207-Math.abs(lag)*.14,20,20,'#dd8230',ink,5);
      if(ring>0){c.globalAlpha=ring;
        for(let side of [-1,1]){place(0,0,side,0,1);line('M117 105Q147 137 136 176M144 94Q181 134 164 188','#ffe89b',8);end()}
        c.globalAlpha=1;
      }
      end()
    }
    wall();
    if(t<6950){

      let pulse=(1-ease(420,1740)), ang=.23*Math.sin((t+35)/133)*pulse;
      place(0,0);
      box(90,43,681,546,'#6c3a2c',ink,7,11);
      for(let i=0;i<8;i++)box(103+i*82,51,81,492,i%2?'#9c5536':'#ad6240','#743e2e',3);
      box(173,72,515,245,'#223f45',ink,9,16);
      box(181,82,498,222,'#284f4c','#e8a665',3,10);
      bell(415,104,.81,ang,t>=90?pulse:0,Math.sin((t+125)/133)*49*pulse);
      box(147,311,563,23,'#cb7743',ink,5,5);
      box(402,337,18,220,'#452b29');box(329,381,164,33,'#392d30',ink,3,7);
      for(let x of [348,474])ellipse(x,397,5,5,gold,null);
      path('M380 426V388A31 31 0 0 1 442 388V426',null,ink,22);
      line('M380 426V388A31 31 0 0 1 442 388V426','#c49763',10);
      box(354,410,115,88,'#dea348',ink,6,13);
      ellipse(411,444,12,12,ink,null);path('M404 444L400 471H422L418 444Z',ink,null);end();
      if(t>=2640){
        let fear=ease(2640,2930)-ease(6145,6950);
        woman(763+62*fear-95*ease(6145,6950),314,1.22,true,leaf,.17*fear-.18*ease(6145,6950),fear*4);
      }
      return;
    }
    if(t<9565){
      arch(262,227,.98);arch(701,227,.98);
      bell(701,228,.6,0,0);
      for(let i=-2;i<=2;i++)line('M'+(262+i*48)+' 224v171',wood,8);
      woman(806-492*ease(7075,8840),353,1.03,true,leaf,-.18);
      return;
    }
    box(0,0,960,540,grad(0,540,'#24474d','#32645f','#1e424a'));
    for(let x=0;x<=960;x+=100)box(x,0,4,540,'#213d4033');
    box(0,0,960,66,wood,ink,6);band(30,'#e9bb73','#7d4230');
    box(-10,461,980,85,wood,ink,6);box(-10,454,980,18,'#d28b55',ink,5);
    let open=t>=11255,pull=ease(11255,11610),release=ease(11995,12650),bend=.27*pull-.13*release;
    let bx=open?734:622,by=103,scale=open?1.16:1.39;
    let tx=bx+scale*(-80*Math.cos(bend)-146*Math.sin(bend)),ty=by+scale*(146*Math.cos(bend)-80*Math.sin(bend));
    let beakX=424-45*pull-32*release,beakY=245+70*release;
    let endX=open?beakX:-10,endY=open?beakY:251;
    if(t>=10385){
      let sag=(1-ease(10835,11250))*240+release*42+21*(1-pull);
      let curve='M'+(endX-4)+' '+endY+'Q'+((tx+endX)/2)+' '+((ty+endY)/2+sag)+' '+tx+' '+ty;
      line(curve,ink,12);line(curve,'#ff6d5c',7)
    }
    bell(bx,by,scale,bend,t<11610?0:1-ease(11890,12450),56*ease(11400,11610)*(1-ease(11640,12100)));
    if(t>=10385){ellipse(tx,ty,12,9,'#ff6d5c',ink,3,-.3);line('M'+tx+' '+ty+'l-7 19','#ff6d5c',6)}
    if(!open)return;
    if(t>=11995)ellipse(221,352,180,36,'#603926',ink,4);
    if(t<11995) {
      path('M0 412L284 412Q312 412 299 430L268 452H0Z','#975439',ink,5);
      line('M0 423H285','#e3ac6f',4);
    }
    place(beakX,beakY,1,release*.16);
    path('M-203 68L-352 47L-313 77L-357 87L-226 111Z','#915033');
    path('M-257 53Q-212 14 -153 -7Q-144 -80 -75 -72Q-20 -67 -35 10Q-23 155 -136 154Q-216 140 -257 53Z','#d18a49',ink,5);
    path('M-240 72Q-156 19 -127 1Q-81 -42 -36 -27Q-18 128 -120 151Q-200 150 -240 72Z','#f5d297',ink,4);
    path('M-149 -7Q-94 -40 -35 -20L-30 -3L-64 6Q-107 -11 -146 12Z','#623d2d',null);
    path('M-246 68Q-162 -18 -126 45Q-112 90 -178 98L-274 99Z','#8e4b30');
    line('M-240 79L-177 54M-211 87L-158 70','#f4bc79',5);
    ellipse(-75,-21,15,17,ink);ellipse(-71,-27,5,5,'#fff4de',null);
    path('M-38 -12L5 0L-40 14Z','#fab94e');
    line('M-37 2L-5 1',ink,3);
    if(t<11995)line('M-166 146L-163 172L-138 172M-103 144L-101 167L-82 167',ink,5);
    end();
    if(t>=11995){
      path('M45 340Q201 412 399 344Q364 478 208 454Q82 453 45 340Z','#af6a34',ink,6);
      let tail='M'+beakX+' '+beakY+'Q'+(beakX-24)+' '+(beakY+6)+' 318 356';
      line(tail,ink,10);line(tail,'#ff6d5c',6);
      for(let i=0;i<14;i++){
        let y=340+i*7, a=i*4;
        line('M'+(41+a)+' '+(y-10)+'Q162 '+(y+43)+' '+(402-a)+' '+(y-11),i%3?'#d6994e':'#ffce7b',5)
      }
      line('M68 324L241 423M173 420L379 329M75 375L322 445','#6d402a',5);
    }
  }
  function portrait(x,y,s,shawl,eyes=false){
    place(x,y,s);
    path('M-115 198Q-128 83 -57 38L49 33Q119 55 120 198Z',cream);
    path('M33 43Q112 60 78 201H12Q49 119 8 60Z',shawl);
    line('M44 63Q77 125 46 199M58 68Q88 127 60 199',cream,3);
    path('M-70 -62Q-88 48 -42 78Q-15 112 22 84Q83 53 66 -47Z',ink);
    path('M-66 -41Q-77 26 -44 40Q-15 54 3 42Q38 56 57 25Q72 -30 53 -50Z',skin);
    for(let xx of [-41,18]){
      place(xx,1);line('M-15 -14Q0 -23 16 -14',ink,5);
      if(eyes)line('M-12 4Q0 12 14 3',ink,4);
      else {ellipse(0,4,12,10,cream,ink,2);ellipse(-4,6,6,7,ink,null)}
      end()
    }
    line('M-9 1L-20 23L-5 23',dark,3);
    path('M-8 38Q-25 26 -46 46Q-32 58 -7 46Q10 59 31 42Q7 27 -8 38Z',ink);
    line('M-23 58Q-12 64 2 57',cream,3);
    path('M-80 -25Q-104 -106 -20 -109Q78 -119 82 -43L65 -29Q2 -48 -80 -25Z',cream);
    line('M-70 -67Q-9 -35 66 -55M-66 -85Q-32 -65 0 -64M22 -96Q31 -84 74 -73','#be8857',4);end()
  }
  function claimant(x,y,older){
    place(x,y,1.08);
    path('M-108 208Q-103 82 -35 51H33Q105 82 115 204Z',older?'#365f5f':'#863a2d');
    path('M-31 35V78L0 110L28 78V35Z',skin);
    line('M-51 72L0 127L44 74M0 127V188',cream,5);
    let hair=older?'#a5a29b':'#382630';
    let shade=older?'#b8754f':'#e1a062';
    for(let i of [-1,1])ellipse(62*i,4,16,22,shade);
    path('M-64 -48Q-73 30 -28 67Q10 96 48 49Q71 16 62 -53Q2 -104 -64 -48Z',shade);
    if(older){
      path('M-66 2Q-92 -48 -48 -80Q15 -123 58 -65Q87 -39 61 7L48 -33Q31 -60 8 -48Q-14 -49 -30 -60Q-60 -54 -66 2Z',hair);
      line('M-54 -58Q-30 -88 3 -81M22 -75Q44 -71 56 -47',cream,4);
      path('M0 29Q-21 14 -46 52Q-11 45 -2 39Q24 53 43 48Q23 18 0 29Z','#68544d');
      line('M-8 55L14 55M-46 19L-54 24M36 19L46 23','#643e33',3);
    }else{
      path('M-58 -6Q-84 -25 -67 -60L-76 -74L-56 -69Q-62 -97 -28 -83L-18 -108Q-1 -96 8 -86Q50 -106 62 -72Q86 -68 67 -6L54 -29L41 -54Q5 -25 -45 -34Z',hair);
      line('M-46 -69Q-25 -58 11 -65M14 -68L33 -78','#865438',4);
      ellipse(2,46,14,9,'#6a312b',ink,3);
    }
    for(let xx of [-28,28]){
      ellipse(xx,1,12,10,cream,ink,2);ellipse(xx+4,1,6,7,ink,null);
      place(xx,-17);line('M-13 1Q-2 -7 13 3',hair,7);end()
    }
    line('M-2 -1L-9 18L6 19','#883e32',3);end()
  }
  function inset(x,y,r){
    place(x,y);
    ellipse(0,0,r+6,r+6,'#a25937',ink,3);ellipse(0,0,r,r,'#fff2cc','#f2c884',4);
    c.beginPath();c.arc(0,0,r-2,0,2*pi);c.clip();c.translate(-x,-y);
  }
  function bread(x,y,s){
    place(x,y,s);
    ellipse(0,9,120,75,'#a95528',ink,5);
    ellipse(0,0,120,73,'#eaa03d',ink,4);
    ellipse(-1,-4,101,57,'#f5b64d','#ae5829',3);
    for(let i=-1;i<=1;i++){
      place(42*i,-11,.85,.4);
      path('M0 -43Q14 -16 2 41Q-19 4 0 -43Z','#fff0b8','#a75d2f',3);end()
    }
    for(let i=0;i<25;i++){let a=i*2*pi/25;ellipse(109*Math.cos(a),62*Math.sin(a),4,1.7,'#fff2ba',null,0,a)}
    end()
  }
  function wheat(x,y,s){
    place(x,y,s);
    line('M0 -28L0 43',red,5);
    for(let i=0;i<3;i++){
      for(let a of [-1,1])ellipse(a*10,i*18-18,6,14,red,null,0,a*.69)
    }
    ellipse(0,-37,6,13,red,null);end()
  }
  function cloth(x,y,s,wave=false){
    place(x,y,s);
    if(wave){
      path('M-168 61Q-134 12 -116 -28C-75 -124 100 -108 126 -20Q151 20 177 61Q147 80 108 65Q63 95 22 76Q-13 95 -41 76Q-106 94 -168 61Z','#fff3cf');
      line('M-150 53Q-52 79 24 59Q91 71 159 54M-112 34L-89 -14M96 1L115 46','#c67854',5);
    }else{
      path('M-94 -72L64 -70L111 63L-65 83Z','#ffefca');
      line('M-80 -58L52 -57L96 53L-55 69Z','#c87857',4)
    }
    wheat(0,0,1.15);end()
  }
  function coin(x,y){
    place(x,y);ellipse(0,4,42,42,'#9d592a',ink,4);
    ellipse(0,0,42,42,'#eba637',ink,4);
    ellipse(0,0,34,34,'#ffd570','#995225',3);
    path('M0 -23L6 -7L22 -8L10 4L14 21L0 12L-14 21L-10 4L-22 -8L-6 -7Z','#c5752b','#9a4e26',2);
    end()
  }
  function price(x,y,s,a=0){
    place(x,y,s);
    box(-168,-42,332,119,'#6c3927',ink,4,8);
    box(-158,-123,21,240,wood,ink,4);box(133,-123,21,240,wood,ink,4);
    let scaleY=Math.cos(a*pi);
    place(0,0,1,0,Math.sign(scaleY)*Math.max(Math.abs(scaleY),.035));
    box(-174,-86,348,172,a>.5?'#ac6141':'#ffdfa6',ink,6,9);
    box(-164,-76,328,152,null,a>.5?'#75412e':'#be7545',3,7);
    if(a<=.5){bread(-81,0,.49);line('M-7 -57V57','#aa613d',3);coin(73,0)}
    else line('M-141 -39Q-77 -33 -14 -40T129 -38M-142 43Q-6 54 102 41M-87 36L31 33','#8a462e',3);
    end();for(let h of [-1,1])ellipse(h*175,0,8,10,gold,ink,3);end()
  }
  function promise(){
    wall();
    if(t<7055){
      if(t>=2230){
        woman(211,154,.91,false,'#87344b',.04);woman(691,160,.98,true,leaf,-.05-.09*Math.sin(pi*ease(2230,3000)));
      }
      table(278);
      ellipse(499,392,278,108,'#715242',ink,6);ellipse(499,388,260,95,'#cd9658',ink,4);
      ellipse(499,390,246,83,'#ebc185','#855537',3);
      bread(498,374,1.02);
      if(t>=3065){
        cloth(199,414,.94);
        pointing(166,393,'#87344b',.72,3.87);
      }
      if(t>=5220)price(775,402,.84);
      return;
    }
    table(0,'#c28553');band(20);
    let turn=ease(10930,11365),cover=ease(12335,13260);
    ellipse(272,163,182,99,'#8b4f39',ink,5);ellipse(272,164,168,89,'#ffd89b',ink,3);
    bread(273,153,1.03);
    if(t>=12335){
      cloth(-182+454*cover,145+18*cover,1.05,true);
      if(t<13600)pointing(cover*415-16,158,leaf,.76,3.57)
    }else cloth(50,101,.72);
    price(220,356,1,turn);
    if(t<7905)fist(706,353,blue,1.05);
    else{
      palm(706,356,blue,1.06);coin(587,356);coin(700,356)
    }
    if(t<9130){
      inset(775,126,107);portrait(811,119,.60,'#284b70');
      let up=t>=7905;
      place(716,147,.62);
      path('M-37 79Q-66 50 -53 -2L-48 -87Q-37 -107 -23 -87L-18 -11L19 -7Q45 -5 42 38L38 81Z',skin);
      if(up)path('M-18 -7L2 -88Q11 -109 27 -84L10 2',skin);
      line('M-32 16L-4 30M-2 3Q20 23 33 12M-17 52Q-1 42 19 43',dark,4);
      box(-49,73,99,42,cream,ink,4,7);end();end()
    }else if(t<12335){
      inset(560,120,85);woman(560,112,.64,true,leaf,-.04-.16*ease(9650,10105),3);end();
      let bend=ease(10510,10930)-ease(11500,12335);
      pointing(391,325+39*bend,leaf,.72,-1.45);
    }
  }
  function brass(x,y,s,a=0,mark=false){
    place(x,y,s,a);
    path('M-20 43V207H-11V225H17V209H59V192H43V170H66V140H18V49Z','#d79533',ink,6);
    line('M-9 61V192M6 145H51M12 197H36','#ffda7e',6);
    let q=new Path2D();
    q.arc(0,0,57,0,2*pi);q.moveTo(32,0);q.arc(0,0,32,0,2*pi,true);
    render(q,'#ebb550',ink,5);
    line('M-42 -14Q-36 -48 8 -44','#fff3b0',6);
    box(-28,48,57,17,'#f0bb57',ink,5,5);
    if(mark){
      line('M-18 74L18 100',ink,10);line('M-18 81L13 104','#ffdb8c',3)
    }
    end()
  }
  function clue(){
    wall();
    if(t<5360){
      box(0,0,317,361,'#2a4747',ink,7);box(317,0,83,392,wood,ink,7);
      box(337,0,22,368,'#ce8050');
      box(-5,361,408,90,'#996449',ink,5);
      line('M0 381H400','#e7ab6b',8);
      box(0,448,965,99,'#cd9166');
      if(t<3080)gleam(281,400,.83);
      let lift=ease(3080,4060);
      if(t>=2235)woman(670,209,.98,true,leaf,-.28+.23*lift);
      if(t>=4060)fist(645,363,leaf,1.06);
      else if(t>=3080){
        place(288+380*lift,397-84*lift,.96,-.11);
        palm(0,0,leaf,1.05);brass(-95,0,.59,-1.52);end();
      }
      return
    }
    if(t<7200){
      claimant(209,185,false);claimant(571,185,true);
      if(t>=6350){
        pointing(185,319,'#863a2d',.65,1.75);
        pointing(533,319,'#365f5f',.65,1.35);
      }
      fist(782,424,leaf,.88);return
    }
    if(t<11235){
      woman(93,100,.80,false,plum,.13);
      box(550,-5,102,552,wood,ink,6);box(565,0,11,551,'#d69358');box(622,0,14,551,'#683524');
      for(let y=0;y<580;y+=64){place(599,y);path('M0 -21L13 0L0 21L-13 0Z','#ba7951',ink,2);end()}
      place(306,170);
      path('M-321 -7L-182 -22Q-151 -96 -72 -105Q-26 -117 -25 -79Q-7 -109 15 -89Q25 -79 24 -64L-28 -43Q-83 3 -32 40L-22 62L-143 87L-322 154Z',skin);
      line('M-165 -44Q-104 -91 -49 -81M-132 -77Q-91 -93 -53 -94',dark,4);
      path('M-155 -26Q-33 -99 18 -64Q80 -45 71 1Q71 19 52 17Q38 16 36 0Q31 -33 0 -36Q-42 -39 -38 7Q-29 36 1 35Q30 36 39 14Q45 -2 62 6Q81 12 62 40Q26 85 -35 61Q-87 91 -163 70',skin);
      line('M-115 35Q-76 40 -58 15M-77 -35Q-98 10 -72 37M44 8Q55 0 67 9M48 -7Q44 -23 57 -26M45 35Q38 24 49 15',dark,3);
      sleeve(-184,30,plum,1.14,pi-.25);
      end();
      let draw=ease(8055,8480),appear=ease(7730,8055);
      let ax=288+draw*36, ay=244+draw*26;
      if(t>=8055){
        line('M288 244L'+ax+' '+ay,red,9);
      }
      pointing(ax+88*(1-appear),ay+84*(1-appear),plum,.88,.99);
      fist(798,357,leaf,.93);
      inset(819,133,100);portrait(819,130,.72,'#284b70',t>=9915);end();
      return
    }
    if(t<12445){
      box(662,0,101,541,wood,ink,6);box(687,0,17,541,'#ce8450');
      if(t<11380)fist(320,257,leaf,1.47);
      else {
        palm(306,272,leaf,1.38,pi/2);
        brass(306,170,1,.18*(1-ease(11380,11595)),t>=11595);
        if(t>=11595&&t<12130)gleam(349,240,.56*(1-ease(11880,12130)));
      }
      return
    }
    let hand=ease(12445,13385),back=ease(13385,14250);
    woman(97,117,.84,false,plum,.13);
    woman(855,94,.76,true,leaf,-.11);
    place(273,303,-1,0,1);palm(0,0,plum,1);end();
    palm(766-141*hand+236*back,290,leaf,.99);
    brass(655-349*hand,234,.75,.13*hand,true);
  }
  if(key==='sound')sound();
  else if(key==='promise')promise();
  else if(key==='clue')clue();
  else wall();
  c.restore();
}
