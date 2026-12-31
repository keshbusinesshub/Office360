/* OFFICE 360 (2026-12-23), AGPL-3.0: a one-line text box from a PDF page grows sideways when you type,
   instead of wrapping onto the row below. Boxes with several lines still wrap. No box cuts its text at the edge.
   The top of each box is set so that its text stays exactly where it was on the page. */
/* Small raised or lowered letters (m2, H2O) in the paragraph at par: the editor draws such text at 65% of its size, but here the size is
   already the small one -> hand over size / 0.65, and how far (EMU) the text stands above or below the text next to it. Other text: its exact size (+ 2^24 = do not round). */
function office360SmallText(d,v,par,turned){
var p=par+19+v.getUint32(par+15,true),n,i,r=[],q,e,x,k,a,b,z,up,s;if(d[p]!==2)return;n=v.getUint32(p+5,true);
for(i=0,p+=9;i<n&&d[p]===0;i++,p=e){e=p+5+v.getUint32(p+1,true);q=p+5;if(d[q]!==1||d[q+5]!==250||d[q+6]!==0)continue;
x={};q+=11+2*v.getUint32(q+7,true);if(d[q]!==251)continue;q++;                       /* after the text */
for(;q<e;q=k){k=q+5+v.getUint32(q+1,true);if(d[q]===111){a=q+6;for(;a<k&&d[a]!==251&&d[a]!==3;)a+=1+4+(d[a]===0||d[a]===4||d[a]===5?2*v.getUint32(a+1,true):0);if(d[a]===3)x.bot=v.getInt32(a+1,true)}
else if(d[q]===0){for(a=q+6;a<k&&d[a]!==251;){if(d[a]===17)x.size=a+1;if(d[a]===2)x.lift=a+1;a+=d[a]===17||d[a]===2||d[a]===15?5:2}}}
if(x.size&&x.lift&&x.bot!==undefined){x.up=v.getInt32(x.lift,true);r.push(x)}}
for(i=0;i<r.length;i++){x=r[i];s=v.getUint32(x.size,true);if(!x.up){v.setUint32(x.size,16777216+s,true);continue}
for(a=i;a>=0&&r[a].up;)a--;for(b=i;b<r.length&&r[b].up;)b++;a=r[a];b=r[b];z=!a?b:!b?a:Math.abs(a.bot-x.bot)<=Math.abs(b.bot-x.bot)?a:b;
if(!z){v.setUint32(x.size,16777216+s,true);v.setInt32(x.lift,0,true);continue}
s=Math.round(s/6.5)*10;up=turned?(x.up>0?.35:-.141)*s*127:z.bot-x.bot;if(Math.abs(up)>4e6)continue;
v.setUint32(x.size,16777216+s,true);v.setInt32(x.lift,(x.up>0?1:-1)*(276824064+Math.round(up)),true)}}
function office360KeepOneLine(d){try{
var v=new DataView(d.buffer,d.byteOffset,d.length),p=4,n=v.getUint32(0,true),i,i2,q,e,k;
var body=[250,1,4,2,0,3,0,0,0,0,4,1,5,0,6,0,7,1,8,0,0,0,0,9,1,0,0,0,10,0,0,0,0,11,0,0,0,0,12,0,13,0,0,0,0,14,0,15,0,0,0,0,17,1,18,1,19,1,251];
for(i=0;i<n&&p+5<d.length;i++,p=e){e=p+5+v.getUint32(p+1,true);q=p+5;
if(d[p]!==1||d[q]!==250||d[q+1]!==251||d[q+2]!==1)continue;
var sp=q+7,next=sp+v.getUint32(q+3,true);if(d[sp]!==250||d[sp+1]!==251||d[sp+2]!==0||d[sp+7]!==250||d[sp+23]!==3)continue;
var height=v.getInt32(sp+24,true)/127;                       /* EMU to 1/100 pt */
if(d[next]!==3||d[next+5]!==0)continue;q=next+10;
for(k=0;k<body.length&&d[q+k]===body[k];k++);if(k<body.length)continue;
d[q+body.length-4]=2;                                        /* vertOverflow: overflow, so slanted letters are not trimmed at the edge */
var par=q+k;if(d[par]!==2||v.getUint32(par+5,true)!==1||d[par+14]!==0||d[par+19]!==250)continue;
k=par+20;while(k<e&&d[k]!==251)k+=d[k]===0?2:5;              /* paragraph attributes */
if(d[k+1]!==0||d[k+6]!==250||d[k+7]!==1)continue;
var line=v.getInt32(k+8,true);if(line>0&&height<line*1.5)d[q+body.length-2]=0; /* wrap: none */
for(i2=sp+28;d[i2]===8||d[i2]===9;)i2+=2;office360SmallText(d,v,par,d[i2]!==251);
if(d[k+13]!==1||d[k+19]!==1||d[k+25]!==2||d[k+31]!==1)continue;
var last=v.getInt32(k+20,true),first=v.getInt32(k+32,true);v.setInt32(k+20,0,true);v.setInt32(k+32,0,true); /* where the lines stand, 1/100 pt */
if(d[i2]!==251||line<=0||first<=0||last<first||last>=158400)continue; /* not for turned text */
if(last-first>line/2)line=Math.max(1,Math.round((last-first)/Math.round((last-first)/line)));
var top=v.getInt32(sp+14,true),up=Math.round((first-.8*line)*127);
v.setInt32(k+8,line,true);v.setInt32(sp+14,up,true);v.setInt32(sp+24,Math.max(127,v.getInt32(sp+24,true)+top-up),true)} /* the editor puts a line at 80% of its height */
}catch(x){}return d}

/* One shape in a PDF can stand for several letters (ffi). The engine's table of these letters: address of the font at 1000 (H[250]); in it the
   letter table and its length, and after that table the address of the full one (entries of 40 bytes: code, 8 letters, count).
   -> res.o360: shape number -> all letters */
function office360Letters(res,H){try{
var f=H[250]>>>2,u=f&&H[f+7]>>>2,n=u&&H[f+9],c=n&&H[u+n]>>>2,s,i,k,m,l,o={};H[250]=0;if(!c||H[c+4]>65536)return res;
for(s=H[c+3]>>>2,i=H[c+4];i>0;i--,s+=10){k=H[s];m=H[s+9];if(m<2||m>8||k<0||k>=n)continue;
for(l='';m>0;m--)l=String.fromCodePoint(H[s+m])+l;
o[f&&H[f+6]&&k<H[f+8]&&H[(H[f+6]>>>2)+k]||k]=Array.from(l.replace(/\0/g,'')).map(function(x){return x.codePointAt(0)})}
Object.defineProperty(res,'o360',{value:o})}catch(x){}return res}
