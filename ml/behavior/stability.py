"""Explore stability using earlier windows without retuning the main run."""
import json
from ml.behavior.experiment import inputs,threshold,metrics,CatBoostClassifier,pd
from pathlib import Path

def run():
    report={}
    for fold in [(0.40,0.55,0.70),(0.55,0.70,0.85)]:
        x,h,y,a,b,cols,_=inputs('Xente',fold)
        frame=pd.concat([x,h],axis=1)
        model=CatBoostClassifier(iterations=200,depth=6,learning_rate=.08,random_seed=42,
            thread_count=5,allow_writing_files=False,verbose=False,cat_features=cols,has_time=True)
        model.fit(frame.iloc[:a],y[:a])
        limit,rule=threshold(y[a:b],model.predict_proba(frame.iloc[a:b])[:,1])
        res=metrics(y[b:],model.predict_proba(frame.iloc[b:])[:,1],limit)
        report[str(fold)]=dict(train=a,validation=b-a,test_rows=len(frame)-b,threshold=limit,rule=rule,test=res)
        print(report[str(fold)],flush=True)
    Path('stability.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    run()
