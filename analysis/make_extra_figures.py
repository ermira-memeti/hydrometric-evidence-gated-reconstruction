from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path(__file__).resolve().parent
figdir=p.parent/'figures'
figdir.mkdir(exist_ok=True)
c=pd.read_csv(p/'crossed_start_duration_cells.csv')
q=c.pivot(index='gap_minutes',columns='start_hour',values='nmae')
fig,ax=plt.subplots(figsize=(7.4,3.6))
im=ax.imshow(q.values,aspect='auto',cmap='Blues')
ax.set_xticks(range(len(q.columns)),[f'{int(h):02d}:00' for h in q.columns])
ax.set_yticks(range(len(q.index)),[str(int(x)) for x in q.index])
ax.set_xlabel('UTC start time');ax.set_ylabel('Gap duration (minutes)')
ax.set_title('Exploratory crossed-start sensitivity: adaptive NMAE')
for i in range(len(q.index)):
 for j in range(len(q.columns)):
  ax.text(j,i,f'{q.iloc[i,j]:.3f}',va='center',ha='center',color='white' if q.iloc[i,j]>0.06 else 'black',fontsize=9)
fig.colorbar(im,ax=ax,label='MAE / frozen station IQR',shrink=.85)
fig.tight_layout();fig.savefig(figdir/'F4_crossed_start_heatmap.png',dpi=170);plt.close(fig)
r=pd.read_csv(p/'exploratory_equal_retention_risk.csv')
fig,ax=plt.subplots(figsize=(7.4,3.8))
for m,label in [('adaptive','Frozen adaptive'),('pchip','PCHIP*'),('localtrend','Local trend*')]:
 a=r[r.method.eq(m)];ax.plot(a.retention_target*100,a.mean_normalized_max_error,marker='o',label=label)
ax.set_xlabel('Retained fraction by method-specific estimated uncertainty (%)');ax.set_ylabel('Mean normalized maximum gap error')
ax.set_title('Exploratory equal-retention risk curves')
ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(figdir/'F5_equal_retention_risk.png',dpi=170);plt.close(fig)
