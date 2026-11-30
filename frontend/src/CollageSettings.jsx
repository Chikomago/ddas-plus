import React,{useEffect,useRef,useState} from 'react';
import {call} from './bridge';
import {Check,ChevronDown,Image as ImageIcon,Pencil,Plus,RefreshCw,Trash2} from 'lucide-react';
import './collage.css';

function currentEntries(form){
 return Object.fromEntries(form.groups.flatMap(group=>group.slots.flatMap(slot=>
  slot.current?[[slot.key,{...slot.current,group:group.key,slot:slot.key}]]:[])));
}

function ShoeDialog({Overlay,shoe,positionLabel,busy,error,onCancel,onConfirm}){
 const [quantity,setQuantity]=useState(shoe.quantity||shoe.quantities[0]);
 const [face,setFace]=useState(shoe.face||shoe.faces[0]?.value);
 const [angle,setAngle]=useState(shoe.angle||'');
 const angles=[...new Map(shoe.angles.filter(item=>item.face===face&&item.quantity===quantity)
  .map(item=>[item.value,item])).values()];
 const selectedAngle=angles.some(item=>item.value===angle)?angle:'';
 return <Overlay title="静物图角度和数量" onClose={()=>{if(!busy)onCancel()}}>
  <div className="collage-shoe-fields">
   {positionLabel&&<p><strong>{positionLabel}</strong></p>}
   <label className="collage-line"><span>数量</span><select disabled={busy} value={quantity} onChange={event=>setQuantity(event.target.value)}>
    {shoe.quantities.map(value=><option key={value}>{value}</option>)}
   </select></label>
   <label className="collage-line"><span>鞋面朝向</span><select disabled={busy} value={face} onChange={event=>setFace(event.target.value)}>
    {shoe.faces.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}
   </select></label>
   <label className="collage-line"><span>鞋头角度</span><select disabled={busy} value={selectedAngle} onChange={event=>setAngle(event.target.value)}>
    <option value="" disabled>选择角度</option>
    {angles.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}
   </select></label>
   {error&&<p className="collage-error" role="alert">{error}</p>}
   <div className="inline collage-shoe-actions">
    <button disabled={busy} onClick={onCancel}>取消</button>
    <button className="primary" disabled={busy||!selectedAngle} onClick={()=>onConfirm({quantity,face,angle:selectedAngle})}>确定</button>
   </div>
  </div>
 </Overlay>;
}

function AlternativeDialog({Overlay,draft,positionLabel,busy,error,onChange}){
 const cancel=()=>{if(!busy)onChange('cancel-alternative')};
 return <Overlay title="备选图" onClose={cancel}>
  <div className="collage-shoe-fields">
   {positionLabel&&<p><strong>{positionLabel}</strong></p>}
   <div className="collage-trades" role="group" aria-label="可选图片">
    {draft.options.map(option=><label className="checkbox" key={option.value}>
     <input type="checkbox" checked={option.checked} disabled={busy||option.disabled}
      onChange={event=>onChange('select-alternative',{code:option.value,checked:event.target.checked})}/>{option.label}
    </label>)}
   </div>
   {draft.selected.length>0&&<ol className="collage-alternative-order" aria-label="备选图优先顺序">
    {draft.selected.map((option,index)=><li key={option.value}>
     <span>{option.label}</span>
     <button disabled={busy||index===0} aria-label={`上移${option.label}`} onClick={()=>onChange('move-alternative',{index,direction:-1})}>上移</button>
     <button disabled={busy||index===draft.selected.length-1} aria-label={`下移${option.label}`} onClick={()=>onChange('move-alternative',{index,direction:1})}>下移</button>
    </li>)}
   </ol>}
   {error&&<p className="collage-error" role="alert">{error}</p>}
   <div className="inline collage-shoe-actions">
    <button disabled={busy} onClick={cancel}>取消</button>
    <button className="primary" disabled={busy} onClick={()=>onChange('confirm-alternative')}>确定</button>
   </div>
  </div>
 </Overlay>;
}

function Setting({setting,onChange}){
 const id=`collage-setting-${setting.key}`;
 if(setting.kind==='select')return <label className="collage-line" htmlFor={id}>
  <span>{setting.label}</span><select id={id} value={setting.value} onChange={event=>onChange(setting.key,event.target.value)}>
   {!setting.options.some(option=>option.value==='')&&<option value="" disabled>请选择</option>}
   {setting.options.map(option=><option key={option.value} value={option.value} disabled={option.disabled}>{option.label}</option>)}
  </select>
 </label>;
 return <div className="collage-line"><span id={id}>{setting.label}</span>
  <div className="inline" role="radiogroup" aria-labelledby={id}>{setting.options.map(option=>
   <label className="checkbox" key={option.value}><input type="radio" name={id}
    checked={setting.value===option.value} disabled={option.disabled}
    onChange={()=>onChange(setting.key,option.value)}/>{option.label}</label>)}</div>
 </div>;
}

function SourceRule({source,index,onChange}){
 return <div className="collage-source-rule">
  {source.choices.map((setting,i)=><Setting key={setting.key} setting={{...setting,label:i===0?'图片位置':'素材类型'}} onChange={onChange}/>)}
  <label className="collage-line"><span>素材序号</span>
   <input key={source.value} aria-label={`规则 ${index+1} 的素材序号`} inputMode="numeric" defaultValue={source.value}
    disabled={source.disabled} onBlur={event=>{
     const value=event.target.value.trim();
     if(value!==source.value)onChange(source.key,value);
    }} onKeyDown={event=>{if(event.key==='Enter'){event.preventDefault();event.target.blur()}}}/>
  </label>
 </div>;
}

function TemplatePicker({templates,available,selected,disabled,onSelect,onDelete}){
 const [open,setOpen]=useState(false);
 const root=useRef(null),trigger=useRef(null);
 useEffect(()=>{
  if(!open)return;
  function dismiss(event){if(!root.current?.contains(event.target))setOpen(false)}
  document.addEventListener('pointerdown',dismiss);
  return()=>document.removeEventListener('pointerdown',dismiss);
 },[open]);
 return <div className="collage-template-picker" ref={root} onKeyDown={event=>{
  if(event.key==='Escape'&&open){event.stopPropagation();setOpen(false);trigger.current?.focus()}
 }}>
  <button ref={trigger} type="button" disabled={disabled} aria-expanded={open} aria-controls="collage-template-list"
   title={selected||undefined} aria-label={selected?`读取模板，当前模板 ${selected}`:'读取模板'} onClick={()=>setOpen(value=>!value)}>
   <span>{selected||'读取模板'}</span><ChevronDown size={15} aria-hidden="true"/>
  </button>
  {open&&<div className="collage-template-menu" id="collage-template-list" role="group" aria-label="模板">
   {templates.length===0&&<p>还没有模板</p>}
   {templates.map(template=><div className="collage-template-option" key={template.name}>
    <button className="collage-template-select" disabled={!available.has(template.name)} aria-pressed={template.name===selected}
     title={available.has(template.name)?template.name:'当前配置无法使用此模板'}
     onClick={()=>{setOpen(false);trigger.current?.focus();onSelect(template.name)}}>
     <span>{template.name}</span>{template.name===selected&&<Check size={15} aria-hidden="true"/>}
    </button>
    <button className="icon-button collage-template-delete" aria-label={`删除模板 ${template.name}`} title="删除模板"
     onClick={()=>{setOpen(false);trigger.current?.focus();onDelete(template.name)}}><Trash2 size={15}/></button>
   </div>)}
  </div>}
 </div>;
}

export default function CollageSettings({api,ask,Overlay}){
 const [listing,setListing]=useState(null),[form,setForm]=useState(null);
 const [login,setLogin]=useState(false),[busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const nativeSnapshot=useRef('');
 const [entries,setEntries]=useState({}),[name,setName]=useState('');
 const [templateName,setTemplateName]=useState(''),[naming,setNaming]=useState(false);
 const [smartGroupKey,setSmartGroupKey]=useState(''),[smartNumber,setSmartNumber]=useState('');

 function acceptList(data){
  setLogin(!!data.login);
  if(!data.login){setListing(data);setForm(null);setEntries({});}
 }
 async function run(work){
  setBusy(true);setError('');
  try{await work()}catch(error){setError(error.message)}finally{setBusy(false)}
 }
 useEffect(()=>{
  if(!login||!api)return;
  let active=true,timer;
  async function check(){
   try{
    const data=await call(api,'collage_open',true);
    if(!active)return;
    if(data.login)timer=setTimeout(check,1500);
    else acceptList(data);
   }catch(error){
    if(active){setError(error.message);setLogin(false)}
   }
  }
  timer=setTimeout(check,1500);
  return()=>{active=false;clearTimeout(timer)};
 },[login,api]);
 const formOpen=!!form;
 useEffect(()=>{
  if(!api||!formOpen||busy)return;
  let active=true,timer;
  async function sync(){
   try{
    const data=await call(api,'collage_update_form','read');
    if(!active)return;
    if(data?.listing){acceptList(data.listing);return}
    if(data?.waitingForNotice){
     nativeSnapshot.current='';
     setForm(current=>current.waitingForNotice?current:{...current,pendingSite:data.site,waitingForNotice:true});
    }else if(data&&JSON.stringify(data)!==nativeSnapshot.current){
     syncForm(data);
    }
   }catch{}
   if(active)timer=setTimeout(sync,1100);
  }
  timer=setTimeout(sync,1100);
  return()=>{active=false;clearTimeout(timer)};
 },[api,formOpen,busy]);
 function openList(){
  setLogin(false);
  return run(async()=>acceptList(await call(api,'collage_open')));
 }
 function openForm(row){
  return run(async()=>{
   const data=await call(api,'collage_form',row?.id||'');
   nativeSnapshot.current=JSON.stringify(data);
   setForm({...data,row});setEntries(currentEntries(data));setTemplateName('');setName('');
  });
 }
 function select(field,value){
  return run(async()=>{
   const data=await call(api,'collage_select',field,value);
   nativeSnapshot.current=JSON.stringify(data);
   setForm(current=>({...current,...data,pendingSite:data.pendingSite||'',skipped:!!data.skipped}));
   setEntries(currentEntries(data));
   if(field==='site'||field==='type')setTemplateName('');
  });
 }
 function syncForm(data){
  nativeSnapshot.current=JSON.stringify(data);
  setForm(current=>({...current,...data,pendingSite:data.pendingSite||'',skipped:!!(data.skipped||(current.skipped&&current.site===data.site&&!data.tradeIds.length))}));
  setEntries(currentEntries(data));
 }
 function updateForm(kind,value){
  return run(async()=>{
   const data=await call(api,'collage_update_form',kind,value);
   syncForm(data);
  });
 }
 function selectImage(group,slot,index){
  updateForm('image',{...slot.options[Number(index)],group:group.key,slot:slot.key});
 }
 function applySmartConfig(){
  return run(async()=>{
   try{
    syncForm(await call(api,'collage_update_form','smart-config',{group:smartGroupKey,number:smartNumber}));
    setSmartGroupKey('');
   }catch(error){
    const data=await call(api,'collage_update_form','read');
    if(data&&!data.listing)syncForm(data);
    throw error;
   }
  });
 }
 function openSmartConfig(group){
  setError('');setSmartNumber('');setSmartGroupKey(group.key);
 }
 function changeColumn(group,slot,action){
  return updateForm('column',{group:group.key,slot:slot.key,action});
 }
 function changeSetting(key,value){
  return updateForm('setting',{key,value});
 }
 function applyTemplate(value){
  const template=listing.templates.find(item=>item.name===value);
  if(!template){setTemplateName('');return}
  run(async()=>{
   try{
    syncForm(await call(api,'collage_update_form','template',template));
    setTemplateName(value);
   }catch(error){
    const data=await call(api,'collage_update_form','read');
    if(data&&!data.listing)syncForm(data);
    throw error;
   }
  });
 }
 async function readForSave(){
  const data=await call(api,'collage_update_form','read');
  if(data?.listing){acceptList(data.listing);throw new Error('深绘表单已关闭，请重新打开配置。')}
  if(!data)throw new Error('请在 Chrome 中打开当前配置。');
  syncForm(data);
  if(!data.site||!data.tradeIds.length||(data.types.length&&!data.type))
   throw new Error('请先选择平台、行业和适用类型。');
  if(data.alternative)throw new Error('请先确认或取消备选图设置。');
  if(data.shoePending)throw new Error('请确认静物图的角度和数量，或取消鞋图设置。');
  const selected=currentEntries(data);
  const enabled=data.groups.filter(group=>group.enabled);
  const missing=enabled.find(group=>group.slots.some(slot=>!selected[slot.key]));
  if(missing)throw new Error(`表单未填写完整，请选择「${missing.label||missing.key}」的所有图片`);
  return {data,choices:Object.values(selected).filter(entry=>enabled.some(group=>group.key===entry.group))};
 }
 function saveTemplate(){
  return run(async()=>{
   const {choices}=await readForSave();
   const templates=await call(api,'collage_save_template',name,choices);
   setListing(current=>({...current,templates}));setName('');setTemplateName(name.trim());setNaming(false);
  });
 }
 function deleteTemplate(value){
  return run(async()=>{
   if(!await ask(`删除模板「${value}」后无法恢复。继续删除？`))return;
   const templates=await call(api,'collage_delete_template',value);
   setListing(current=>({...current,templates}));
   if(templateName===value)setTemplateName('');
  });
 }
 function saveForm(){
  return run(async()=>{
   const {data,choices}=await readForSave();
   if(!await ask(form.row?'保存后将替换所选位置的图片。若更改尺寸，同组的其他位置也可能受影响。继续保存？':'确认在深绘新增这条选图配置？'))return;
   acceptList(await call(api,'collage_save',choices,{site:data.site,type:data.type,tradeIds:data.tradeIds}));
  });
 }
 const waitingForNotice=!!(form?.row&&form.waitingForNotice);
 const ready=!!(form&&!waitingForNotice&&!form.skipped&&form.site&&form.tradeIds.length&&(!form.types.length||form.type));
 const tradeKind=form?.trades.find(item=>item.checked)?.shoe;
 const templates=listing?.templates||[];
 const available=new Set(ready?templates.filter(item=>item.site===form.site&&item.type===form.type
  &&item.images.every(image=>form.groups.some(group=>group.key===image.group&&group.slots.some(slot=>
   slot.key===image.slot&&slot.options.some(option=>option.code===image.code&&option.size===image.size))))).map(item=>item.name):[]);

 const smartGroup=form?.groups.find(group=>group.key===smartGroupKey);
 const modalSlot=form?.shoe?.slot||form?.alternative?.slot;
 const modalGroup=modalSlot&&form.groups.find(group=>group.slots.some(slot=>slot.key===modalSlot));
 const picturePosition=modalGroup?.slots.find(slot=>slot.key===modalSlot);
 const positionLabel=picturePosition?`${modalGroup.label||modalGroup.key} · 位置 ${picturePosition.position}`:'';

 return <section className="collage-settings">
  <div className="collage-scroll">
  <div className="collage-heading">
   <div className="collage-home-title"><ImageIcon size={17} aria-hidden="true"/><h2>选图配置</h2></div>
   {listing&&!form&&<div className="inline"><button disabled={busy} onClick={openList}><RefreshCw size={14} aria-hidden="true"/>刷新</button><button className="primary" disabled={busy} onClick={()=>openForm()}><Plus size={15} aria-hidden="true"/>新增</button></div>}
   {form&&<button disabled={busy||waitingForNotice} onClick={openList}>返回列表</button>}
  </div>
  {error&&!form&&<p className="collage-error" role="alert">{error}</p>}
  {!listing&&<div className="collage-entry">
   <p>{login?'请在 Chrome 中登录深绘，登录后会自动打开配置列表。':'打开深绘，查看现有配置或新增选图配置。'}</p>
   <button className="primary" disabled={!api||busy} onClick={openList}>{login?'重新打开':'打开配置'}</button>
  </div>}
  {listing&&!form&&(listing.rows.length?<div className="collage-list"><table aria-label="选图配置列表">
   <thead><tr><th scope="col">平台</th><th scope="col">行业</th><th scope="col">适用类型</th><th scope="col">操作</th></tr></thead>
   <tbody>{listing.rows.map(row=><tr key={row.id}><th scope="row">{row.site}</th><td>{row.trades}</td><td>{row.type}</td>
    <td><button disabled={busy} onClick={()=>openForm(row)} aria-label={`修改${row.site} · ${row.trades}`}><Pencil size={13} aria-hidden="true"/>修改</button></td></tr>)}</tbody>
  </table></div>:<div className="collage-list-empty"><p>还没有选图配置。</p></div>)}
  {form&&<fieldset disabled={busy}>
   <h3>{form.row?'修改配置':'新增配置'}</h3>
    <label className="collage-line"><span>平台</span><select value={form.pendingSite||form.site} onChange={event=>select('site',event.target.value)}>
     <option value="" disabled>选择平台</option>
     {form.sites.map(item=><option key={item.value} value={item.value} disabled={item.disabled}>{item.label}</option>)}
    </select></label>
    {waitingForNotice&&<p role="status">当前平台所有行业已配置完整</p>}
    {form.skipped&&<p role="status">已跳过。当前平台所有行业都已配置。</p>}
    {form.site&&!form.skipped&&!waitingForNotice&&<>
     <div className="collage-line"><span>行业</span><div className="collage-trades">{form.trades.map(item=>
      <label className="checkbox" key={item.value}><input type="checkbox" checked={item.checked}
       disabled={item.disabled||(tradeKind!==undefined&&item.shoe!==tradeKind)}
       onChange={()=>select('tradeIds',item.value)}/>{item.label}</label>)}
      {!form.trades.length&&<span>深绘未显示可选行业。</span>}
     </div></div>
     {form.types.length>0&&<label className="collage-line"><span>适用类型</span>
      <select value={form.type} onChange={event=>select('type',event.target.value)}>
       <option value="" disabled>选择适用类型</option>
       {form.types.map(item=><option key={item.value} value={item.value} disabled={item.disabled}>{item.label}</option>)}
      </select></label>}
    </>}
   {ready&&<>
    {form.settings?.length>0&&<details className="collage-options">
     <summary>通用设置</summary>
     <div className="collage-option-fields">{form.settings.map(setting=><Setting key={setting.key} setting={setting} onChange={changeSetting}/>)}</div>
    </details>}
    {!form.groups.length&&<p>当前表单没有可配置的图片位置。请在 Chrome 中检查图片设置。</p>}
    {form.groups.map(group=><div className={`collage-group${group.enabled?'':' collage-group-inactive'}`} key={group.key}>
     <div className="collage-group-heading"><h3>{group.label||group.key}</h3>
     {group.toggle&&<div className="inline" role="radiogroup" aria-label={`${group.label}状态`}>
      {[false,true].map(enabled=><label className="checkbox" key={String(enabled)}>
       <input type="radio" name={`collage-state-${group.key}`} checked={group.enabled===enabled}
        onChange={()=>updateForm('status',{group:group.key,enabled})}/>{enabled?'启用':'禁用'}</label>)}
     </div>}</div>
     {group.enabled&&group.sizes?.length>0&&<label className="collage-line"><span>尺寸</span>
      <select value={group.size} onChange={event=>updateForm('size',{group:group.key,size:event.target.value})}>
       <option value="" disabled>选择尺寸</option>
       {group.sizes.map(size=><option key={size} value={size}>{size.replace('*',' × ')}</option>)}
      </select></label>}
     {group.enabled&&group.slots.map(slot=>{
      const current=entries[slot.key];
      const index=current?slot.options.findIndex(option=>option.code===current.code&&option.size===current.size):-1;
      return <div className="collage-line" key={slot.key}><label htmlFor={`collage-${slot.key}`}>位置 {slot.position}</label><div className="collage-picture">
       <select id={`collage-${slot.key}`} value={index<0?'':index} onChange={event=>selectImage(group,slot,event.target.value)}>
        <option value="" disabled>选择图片</option>
        {slot.options.map((option,i)=>(i===index||!group.size||!option.size||option.size===group.size)&&
         <option key={i} value={i}>{option.name}{option.custom?` · ${option.code}`:''}{option.size?` · ${option.size}`:''}</option>)}
       </select>
       {tradeKind&&current?.code==='G'&&<button disabled={form.shoePending} onClick={()=>selectImage(group,slot,index)}>设置角度和数量</button>}
       {slot.hasAlternative&&<button disabled={!current?.configured}
        title={current?.configured?undefined:'先选择首选图'} onClick={()=>updateForm('open-alternative',slot.key)}>
        备选图{slot.alternatives.length>0&&`（${slot.alternatives.length}）`}</button>}
       </div>
      </div>;
     })}
     {group.enabled&&(group.settings?.length>0||group.sources?.length>0)&&<details className="collage-options">
      <summary>取图设置</summary>
      <div className="collage-option-fields">
       {group.settings?.map(setting=><Setting key={setting.key} setting={setting} onChange={changeSetting}/>)}
       {group.sources?.map((source,index)=><SourceRule key={source.key} source={source} index={index} onChange={changeSetting}/>)}
      </div>
     </details>}
     {group.enabled&&group.slots.length>0&&<div className="collage-group-actions">
      <div className="inline collage-column-actions">
       {group.slots.flatMap(slot=>(slot.columnActions||[]).map(control=>
        <button key={`${slot.key}-${control.action}`} disabled={!control.enabled}
         onClick={()=>changeColumn(group,slot,control.action)}>{control.label}</button>))}
      </div>
      <button onClick={()=>openSmartConfig(group)}>智能配置</button>
     </div>}
    </div>)}
   </>}
  </fieldset>}
  </div>
  {form&&<div className="collage-save-bar">
   {error&&!form.shoe&&!form.alternative&&!naming&&!smartGroup&&<p className="collage-error" role="alert">{error}</p>}
   <div className="collage-toolbar-templates">
    <TemplatePicker templates={templates} available={available} selected={templateName} disabled={busy||waitingForNotice}
     onSelect={applyTemplate} onDelete={deleteTemplate}/>
    <button disabled={busy||waitingForNotice||!ready} onClick={()=>{setName('');setError('');setNaming(true)}}>保存模板</button>
   </div>
   <button className="primary" disabled={busy||waitingForNotice||!ready} onClick={saveForm}>保存配置</button>
  </div>}
  {smartGroup&&<Overlay title="智能配置" onClose={()=>{if(!busy){setError('');setSmartGroupKey('')}}}>
   <form className="collage-shoe-fields" onSubmit={event=>{event.preventDefault();if(!busy&&smartNumber.trim())applySmartConfig()}}>
    <p><strong>{smartGroup.label||smartGroup.key}</strong> · {smartGroup.slots.length} 个图片位置</p>
    <label className="collage-line"><span>模板编号</span>
     <input value={smartNumber} maxLength={80} placeholder="输入 PZAA 开头的模板编号" disabled={busy}
      onChange={event=>setSmartNumber(event.target.value)}/>
    </label>
    {error&&<p className="collage-error" role="alert">{error}</p>}
    <div className="inline collage-shoe-actions">
     <button type="button" disabled={busy} onClick={()=>{setError('');setSmartGroupKey('')}}>取消</button>
     <button type="submit" className="primary" disabled={busy||!smartNumber.trim()}>应用</button>
    </div>
   </form>
  </Overlay>}
  {naming&&<Overlay title="保存模板" onClose={()=>{if(!busy)setNaming(false)}}>
   <form className="collage-shoe-fields" onSubmit={event=>{event.preventDefault();if(!busy&&name.trim())saveTemplate()}}>
    <label className="collage-line"><span>模板名称</span>
     <input value={name} maxLength={80} disabled={busy} onChange={event=>setName(event.target.value)}/>
    </label>
    {error&&<p className="collage-error" role="alert">{error}</p>}
    <div className="inline collage-shoe-actions">
     <button type="button" disabled={busy} onClick={()=>setNaming(false)}>取消</button>
     <button type="submit" className="primary" disabled={busy||!name.trim()}>保存</button>
    </div>
   </form>
  </Overlay>}
  {form?.alternative&&!form.shoe&&<AlternativeDialog Overlay={Overlay} draft={form.alternative}
   positionLabel={positionLabel} busy={busy} error={error} onChange={updateForm}/>}
  {form?.shoe&&<ShoeDialog key={form.shoe.slot} Overlay={Overlay} shoe={form.shoe} positionLabel={positionLabel} busy={busy} error={error}
   onCancel={()=>updateForm('cancel-shoe')} onConfirm={settings=>updateForm('confirm-shoe',settings)}/>}
 </section>;
}
