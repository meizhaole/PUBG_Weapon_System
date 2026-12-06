"""核验正式模型交接：批量、单条、部署预测及文件配对。"""
import hashlib
import json
import platform
import shutil
from pathlib import Path
import importlib.metadata as md
import joblib
import numpy as np
import pandas as pd
from audio_features import extract_features, feature_extractor_signature
import predict

ROOT=Path(__file__).resolve().parent
SHA="9a4dcb64e8b18fd292c7529c5907a99123e5a585"
def main():
    out=ROOT/'outputs/formal'
    meta=json.loads((out/'models/feature_columns.json').read_text(encoding='utf-8'))
    assert meta['source']=='audio_reextracted'
    assert meta['extractor_sha256']==feature_extractor_signature()
    assert meta['model_sha256']==hashlib.sha256((out/'models/best_model.joblib').read_bytes()).hexdigest()
    columns=meta['feature_columns']
    table=pd.read_csv(ROOT/'outputs/features/test_basic_mfcc.csv')
    filename='m4_0m_center_0366.mp3'
    selected=table[table.filename==filename]
    assert len(selected)==1
    row=selected.iloc[0]
    audio=ROOT/'data/gun_sound_v2/gun_sound_test'/filename
    single=extract_features(str(audio),meta['feature_set'])
    batch_values=row[columns].to_numpy(dtype=float)
    single_values=np.array([single[c] for c in columns])
    np.testing.assert_allclose(single_values,batch_values,rtol=1e-8,atol=1e-8)
    model=joblib.load(out/'models/best_model.joblib')
    batch_label=str(model.predict(pd.DataFrame([batch_values],columns=columns))[0])
    single_label=str(model.predict(pd.DataFrame([single_values],columns=columns))[0])
    (ROOT/'models').mkdir(exist_ok=True)
    for name in ['best_model.joblib','feature_columns.json']:
        shutil.copy2(out/'models'/name,ROOT/'models'/name)
    result=predict.predict_mp3(str(audio))
    assert result['ok'],result
    assert result['label']==batch_label==single_label
    assert predict.is_prediction_available()
    counts={}
    for split in ['train','test']:
        frame=pd.read_csv(ROOT/f'outputs/features/{split}_basic_mfcc.csv')
        failures=pd.read_csv(ROOT/f'outputs/features/{split}_basic_mfcc.errors.csv')
        counts[split]={'success':len(frame),'failed':len(failures),'classes':frame.weapon.nunique(),'minimum_class_samples':int(frame.weapon.value_counts().min())}
        assert frame.weapon.nunique()==38
    assert counts['train']['success']==1317 and counts['test']['success']==878
    assert counts['train']['minimum_class_samples']>=3
    versions={name:md.version(name) for name in ['numpy','pandas','scikit-learn','librosa','soundfile','joblib','matplotlib','scipy']}
    summary={'git_commit':SHA,'python':platform.python_version(),'versions':versions,'counts':counts,'sample':{'filename':filename,'true_label':str(row.weapon),'batch_prediction':batch_label,'single_prediction':single_label,'predict_mp3':result,'maximum_feature_absolute_error':float(np.max(np.abs(single_values-batch_values))),'consistent':True},'source_groups':'unconfirmed; sample-level stratified training CV; no claim of cross-recording independence','extractor_sha256':meta['extractor_sha256'],'model_sha256':meta['model_sha256']}
    (out/'handoff_verification.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
