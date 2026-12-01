/* Minimal stand-in for the Grist plugin API, for local development only.
   Open grist-widget.html?mock          -> editable, data kept in this browser (localStorage)
   Open grist-widget.html?mock=readonly -> simulates a viewer without edit rights
   Open grist-widget.html?mock=reset    -> starts again from mock-data.json (or empty tables)
   The tables are filled from mock-data.json when that file exists, and refilled when it changes
   (a local copy of the real data, not committed: see .gitignore). */
(function(){
    const KEY='mock-grist-doc', params=new URLSearchParams(location.search), mode=params.get('mock');
    if(mode==='reset')localStorage.removeItem(KEY);
    const load=()=>JSON.parse(localStorage.getItem(KEY)||'{}');   // {Table:{cols:[...], rows:{id:{...}}, next:1}}
    const save=d=>localStorage.setItem(KEY,JSON.stringify(d));
    const clone=x=>JSON.parse(JSON.stringify(x));

    function apply(doc,a){
        const [type,table,...rest]=a, t=doc[table];
        if(type!=='AddTable'&&!t)throw new Error('KeyError: table '+table);
        switch(type){
            case 'AddTable':
                if(doc[table])throw new Error('Table exists: '+table);
                doc[table]={cols:rest[0].map(c=>c.id),rows:{},next:1};
                return null;
            case 'AddRecord':{
                const id=t.next++; t.rows[id]={...rest[1]}; return id;}
            case 'BulkAddRecord':{
                const n=rest[0].length, ids=[];
                for(let i=0;i<n;i++){const id=t.next++;ids.push(id);t.rows[id]={};
                    for(const k in rest[1])t.rows[id][k]=rest[1][k][i];}
                return ids;}
            case 'UpdateRecord':
                if(!t.rows[rest[0]])throw new Error('KeyError: row '+rest[0]);
                Object.assign(t.rows[rest[0]],rest[1]); return null;
            case 'BulkUpdateRecord':
                rest[0].forEach((id,i)=>{
                    if(!t.rows[id])throw new Error('KeyError: row '+id);
                    for(const k in rest[1])t.rows[id][k]=rest[1][k][i];});
                return null;
            case 'BulkRemoveRecord':
                rest[0].forEach(id=>delete t.rows[id]); return null;
            default: throw new Error('Unsupported action in mock: '+type);
        }
    }

    window.grist={
        ready(){},
        docApi:{
            async listTables(){
                // start from the local copy of the data, and reload it whenever mock-data.json changes
                try{
                    const r=await fetch('mock-data.json',{cache:'no-store'});
                    if(r.ok){const txt=await r.text();
                        if(localStorage.getItem(KEY+'-seed')!==txt||!localStorage.getItem(KEY)){
                            save(JSON.parse(txt)); localStorage.setItem(KEY+'-seed',txt);}}
                }catch(e){}
                return Object.keys(load());
            },
            async fetchTable(name){
                const t=load()[name]; if(!t)throw new Error('KeyError: table '+name);
                const ids=Object.keys(t.rows).map(Number).sort((a,b)=>a-b), out={id:ids};
                t.cols.forEach(c=>out[c]=ids.map(id=>t.rows[id][c]??null));
                return out;
            },
            async applyUserActions(actions){
                if(mode==='readonly')throw new Error('No write access');
                const doc=clone(load());                       // all-or-nothing, like Grist
                const retValues=actions.map(a=>apply(doc,a));
                save(doc);
                console.log('[mock-grist]',actions);
                return {retValues};
            }
        }
    };
    window.mockGrist={dump:()=>load(),reset:()=>{localStorage.removeItem(KEY);location.reload();}};
})();
