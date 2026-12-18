(()=>{
  // Find vacancy cards: div.vacancy-card OR any div whose id is numeric
  const cards=[...document.querySelectorAll('div[id]')].filter(d=>/^\d+$/.test(d.id));
  const out=[];
  for(const d of cards){
    const id=d.id;
    const titleEl=d.querySelector('a[data-qa="serp-item__title"],a[data-qa="vacancy-serp__vacancy-title"]');
    if(!titleEl) continue;
    const t=titleEl.innerText.trim();
    if(!t) continue;
    const txt=d.innerText.replace(/\s+/g,' ').replace(/Apply\s*$/,'').trim();
    // salary: match "от X ₽" / "X – Y ₽" / "до X ₽" patterns, keep "per month" context
    let sal='';
    let m=txt.match(/(?:от |до )?[\d\s\u00A0]+–[\d\s\u00A0]+ ₽[^ ]*(?: per month)?|(?:от|до) [\d\s\u00A0]+ ₽[^ ]*(?: per month)?|[0-9\u00A0\s]+₽[^ ]*(?: per month)?/);
    if(m) sal=m[0].replace(/\s+/g,' ').trim();
    // get the salary-ish sentence from card text (first ~90 chars after title)
    const emps=[...d.querySelectorAll('[data-qa*="employer"],a[data-qa="vacancy-serp__vacancy-employer"]')];
    let company='';
    for(const e of emps){const c=e.innerText.trim();if(c && !/companies/i.test(c) && !/^wrapper-/i.test(c)){company=c;break;}}
    if(!company){
      // fallback: after the format line, company is the next text; use the known pattern
      const afterTitle=txt.split(t)[1]||'';
      const fmtMatch=afterTitle.match(/Remote|Офис|Гибрид/g);
      const seg=afterTitle.split(/Remote|Офис|Гибрид/);
      company=(seg[1]||'').replace(/^(Payments:[^]*)?/,'').trim().split(/\s{2,}|Reviews|\d\.\d/)[0].trim();
    }
    out.push({id,title:t,company,salary:sal,cardTxt:txt.slice(0,140)});
  }
  return JSON.stringify(out);
})()