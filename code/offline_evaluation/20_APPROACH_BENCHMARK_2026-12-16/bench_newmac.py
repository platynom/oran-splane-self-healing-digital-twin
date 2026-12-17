exec(open('_tshw_defs.py').read())
torch.manual_seed(0); np.random.seed(0)
X,y,_=mk(PS2,s2,True,False); m=train(X,y)
rows=[]
Wt=r2[r2.grp!='leadin']
rows+=summarize(unit_verdicts(m,PR2,Wt,False),'TS-TF (attacker MAC as seen in training)','P2-newMAC')
for sl,(d,mal,w) in PR2.items():
    d.loc[d.src==ATT,'src']='dead00000001'
rows+=summarize(unit_verdicts(m,PR2,Wt,False),'TS-TF (attacker MAC replaced by unseen MAC)','P2-newMAC')
D=pd.DataFrame(rows); D.to_csv('out/p2_newmac.csv',index=False); D['cell']=D.attack.astype(str)+'/'+D.n.astype(str); print(D.pivot_table(index='group',columns='method',values='cell',aggfunc='first').to_string())
