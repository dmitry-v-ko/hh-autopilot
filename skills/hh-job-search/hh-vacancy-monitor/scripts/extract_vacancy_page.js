(()=>{
  const out={};
  // Title
  const titleEl=document.querySelector('h1[data-qa="vacancy-title"]');
  out.title=titleEl?titleEl.innerText.trim():'';
  out.url=location.href;
  out.id=location.pathname.split('/').pop();
  // Salary
  const sal=document.querySelector('[data-qa="vacancy-salary-compensation-type-net"]')||document.querySelector('[data-qa="vacancy-salary-compensation-type-gross"]');
  out.salary=sal?sal.innerText.replace(/\s+/g,' ').trim():'';
  // Company
  const comp=document.querySelector('[data-qa="vacancy-serp__vacancy-employer"]')||document.querySelector('a[data-qa="vacancy-company-name"]')||document.querySelector('[data-qa="vacancy-view-raw-company"]');
  out.company=comp?comp.innerText.trim():'';
  // Experience
  const exp=document.querySelector('[data-qa="vacancy-experience"]');
  out.experience=exp?exp.innerText.trim():'';
  // Work schedule / format
  const sched=[...document.querySelectorAll('[data-qa="vacancy-view-employment-mode"]')].map(e=>e.innerText.trim());
  out.schedule=sched;
  // Description
  const desc=document.querySelector('[data-qa="vacancy-description"]');
  out.description=desc?desc.innerText.replace(/\s+/g,' ').trim():'';
  // Already applied detect
  out.already=false;
  const btns=[...document.querySelectorAll('a,button')].map(b=>b.innerText.trim());
  if(btns.some(t=>/Отклик(нуться)?\s*отправлен|Вы отклик/i.test(t))) out.already=true;
  return JSON.stringify(out);
})()
