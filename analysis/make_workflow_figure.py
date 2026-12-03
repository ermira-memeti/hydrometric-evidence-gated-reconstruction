from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
fig,ax=plt.subplots(figsize=(12,4.20),dpi=235)
fig.patch.set_facecolor('white');ax.set_xlim(0,12);ax.set_ylim(0,4.2);ax.axis('off')
NAVY='#12344E';BLUE='#1F6E92';EDGE='#8BB2C7';GRAY='#5B6D7A';LIGHT='#EDF4F7';MINT='#EAF4EE';CREAM='#FAF1E6'
def box(x,y,w,h,txt,fill=LIGHT,edge=EDGE,bold=False,fs=9):
 a=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.045,rounding_size=0.085',linewidth=1.07,edgecolor=edge,facecolor=fill)
 ax.add_patch(a);ax.text(x+w/2,y+h/2,txt,ha='center',va='center',color=NAVY,fontsize=fs,fontweight='bold' if bold else 'normal',linespacing=1.23)
def arrow(a,b,color=BLUE):
 ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=11,color=color,linewidth=1.3,connectionstyle='arc3'))
ax.text(.23,3.93,'Source-constrained retrospective reconstruction',fontsize=13,fontweight='bold',color=NAVY)
box(.22,2.83,2.16,.73,'Original observations\n+ integrity hashes',bold=True,fs=9.2)
box(2.95,2.83,2.18,.73,'Series, quality, unit\nand datum validation',bold=True,fs=9.0)
box(5.71,2.83,2.19,.73,'Visible-context\nreconstruction',bold=True,fs=9.2)
box(8.49,2.83,3.07,.73,'Whole-gap envelope\nand issuance rule',bold=True,fs=9.3)
for a,b in [((2.41,3.19),(2.89,3.19)),((5.17,3.19),(5.66,3.19)),((7.94,3.19),(8.44,3.19))]:arrow(a,b)
box(8.61,1.78,1.37,.58,'Accepted\nestimate',fill=MINT,edge='#91BCA2',bold=True,fs=8.6)
box(10.37,1.78,1.37,.58,'Abstention\n+ reason',fill=CREAM,edge='#C7AC89',bold=True,fs=8.6)
arrow((9.35,2.76),(9.30,2.42));arrow((10.62,2.76),(10.98,2.42))
box(.24,1.73,2.13,.69,'Concealed targets\n(scoring branch only)',fill=CREAM,edge='#C7AC89',fs=9)
box(2.95,1.73,2.20,.69,'Error, coverage\nand retention metrics',fill='#F6F8F9',edge='#BACAD4',fs=8.9)
arrow((2.43,2.07),(2.90,2.07),color='#C18747')
ax.text(.27,1.48,'No hidden value enters prediction or gating',fontsize=7.7,style='italic',color=GRAY)
box(2.98,.32,6.18,.61,'Auditable evidence record: IDs · source hashes · processing/revision times\n· selected method · uncertainty interval · accepted/abstained status',fill='#F3F5F6',edge='#BACAD4',fs=8.25)
arrow((9.31,1.72),(8.23,1.02));arrow((11.00,1.72),(8.77,1.02))
ax.text(11.57,.37,'Protocol v3',fontsize=8,color=GRAY,ha='right')
fig.savefig(Path(__file__).resolve().parents[1]/'figures'/'F0_framework_workflow.png',dpi=235,bbox_inches='tight',pad_inches=.06)
plt.close(fig)
