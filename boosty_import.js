/* Local CSV parsing. Only explicitly mapped, validated fields reach loopback. */
'use strict';
(function(root){
const MAX_ROWS=2000,MAX_BYTES=2*1024*1024,MAX_COLS=64;
function delimiter(text){let q=false,counts={',':0,';':0,'\t':0};for(let i=0;i<text.length;i++){const c=text[i];if(c==='"'){if(q&&text[i+1]==='"'){i++;continue}q=!q;}else if(!q){if(c==='\n'||c==='\r')break;if(c in counts)counts[c]++;}}const sorted=Object.entries(counts).sort((a,b)=>b[1]-a[1]);if(!sorted[0][1]||sorted[0][1]===sorted[1][1])throw Error('delimiter');return sorted[0][0];}
function parse(text,sep=delimiter(text),allowEmpty=false){
 text=text.replace(/^\ufeff/,'');if(text.includes('\0'))throw Error('encoding');let rows=[],row=[],cell='',quoted=false,closed=false;
 function column(){if(cell.length>4096||row.length>=MAX_COLS)throw Error('bounds');row.push(cell);cell='';closed=false;}
 function line(){column();if(row.some(v=>v.trim()))rows.push(row);row=[];if(rows.length>MAX_ROWS+1)throw Error('rows');}
 for(let i=0;i<text.length;i++){const c=text[i];if(quoted){if(c==='"'){if(text[i+1]==='"'){cell+='"';i++;}else{quoted=false;closed=true;}}else cell+=c;continue;}
 if(closed&&c!==sep&&c!=='\r'&&c!=='\n')throw Error('quote');
 if(c==='"'){if(cell.length)throw Error('quote');quoted=true;}else if(c===sep)column();else if(c==='\r'||c==='\n'){if(c==='\r'&&text[i+1]==='\n')i++;line();}else cell+=c;
 }
 if(quoted)throw Error('quote');if(cell.length||row.length||closed)line();if(rows.length<(allowEmpty?1:2))throw Error('empty');const headers=rows.shift().map(x=>x.trim());if(headers.length<2||rows.some(r=>r.length!==headers.length))throw Error('shape');return {headers,rows,sep};
}
function safeText(value,limit=120,required=false){let s=String(value??'').trim();if(s.length>limit||(required&&!s)||/[\x00-\x1f\x7f@]|:\/\//.test(s)||/^\+?[\d\s().-]{7,}$/.test(s))throw Error('private');return s;}
function date(value){let s=String(value??'').trim();if(!s)return '';let m=/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2})(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})?)?$/.exec(s),parts;if(m){parts=[m[1],m[2],m[3],m[4],m[5],m[6]];const z=m[8];if(z&&z!=='Z'&&(Number(z.slice(1,3))>23||Number(z.slice(4,6))>59))throw Error('date');}else{m=/^(\d{2})\.(\d{2})\.(\d{4})(?: (\d{2}):(\d{2})(?::(\d{2}))?)?$/.exec(s);if(!m)throw Error('date');parts=[m[3],m[2],m[1],m[4],m[5],m[6]];}let [y,mo,d,h,mi,se]=parts.map(x=>Number(x||0));if(!y||mo<1||mo>12||d<1||h>23||mi>59||se>59)throw Error('date');const leap=y%4===0&&(y%100!==0||y%400===0),days=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];if(d>days[mo-1])throw Error('date');return s;}
function sensitiveHeader(h){return /(email|e-mail|phone|телефон|почта|плат[её]ж|payment|card|карта|address|адрес|billing|фио|real.?name)/i.test(h)}
function mapRows(parsed,mapping,statusMap,planMap){let out=[],rejected=0;const get=(r,k)=>Number.isInteger(mapping[k])&&mapping[k]>=0&&!sensitiveHeader(parsed.headers[mapping[k]])?r[mapping[k]]??'':'';for(const r of parsed.rows){try{let id=get(r,'id').trim(),name=safeText(get(r,'name'));if(id.length>128||(id&&(!/^[A-Za-z0-9_.-]+$/.test(id)||/^(?:\d{11}|\d{13,19})$/.test(id))))throw Error('identity');const status=statusMap.get(get(r,'status').trim())||'unknown',plan=planMap.get(get(r,'plan').trim())||'unknown';const dates={started:date(get(r,'started')),cancelled:date(get(r,'cancelled')),expired:date(get(r,'expired'))};if(!id&&!name&&status==='unknown'&&plan==='unknown'&&!Object.values(dates).some(Boolean))throw Error('no evidence');out.push({id,name,status,plan,...dates});}catch{rejected++;}}return {rows:out,rejected};}
root.BoostyCSV={MAX_ROWS,MAX_BYTES,parse,safeText,date,mapRows,sensitiveHeader};if(typeof module!=='undefined')module.exports=root.BoostyCSV;
})(typeof window!=='undefined'?window:globalThis);
