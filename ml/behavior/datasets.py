"""Fetch public benchmark files at fixed revisions and verify their exact contents."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
import argparse

XENTE = "https://huggingface.co/datasets/mkbadeniyi/fraud-detection-benchmark/resolve/1d38c677745226a7cf925fa79dddaae73cd4d5dc/fraud_datasets/"
IEEE = "https://huggingface.co/datasets/aliceczr/ieee-fraud-detection/resolve/c908df307713c748cc348e3049369f16333e2b5c/"
FILES = {
    "xente_mobile_money_uganda_real.parquet": (XENTE,"61F44875C0B688D646A0ED944092E9C13C6D6CCF28F48DB396450D8A5CF19194"),
    "train_identity.csv": (IEEE,"B63C725D8377BE90A995268D97F347C17D456B95DB45807ADCF9F59CD603C37C"),
    "train_transaction.csv": (IEEE,"3A5C83AB6B3CC13DCABE5FFA9F522307FD5F7F7B6E6F6A60C32284CA6283D642")
}

def verify(file,digest):
    h = sha256()
    with file.open('rb') as stream:
        while chunk:=stream.read(1024*1024):
            h.update(chunk)
    if h.hexdigest().upper()!=digest:
        raise ValueError('Unexpected contents: '+str(file))
    print('OK',file)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dataset',choices=['Xente','IEEE','both'])
    option=parser.parse_args().dataset
    for name,(prefix,digest) in FILES.items():
        if option!='both' and (option=='IEEE')!=(prefix==IEEE):
            continue
        file=Path(name)
        if file.exists():
            verify(file,digest)
            continue
        temp=file.with_suffix('.download')
        with urlopen(prefix+name,timeout=100) as response,temp.open('wb') as out:
            while chunk:=response.read(1024*1024):
                out.write(chunk)
        verify(temp,digest)
        temp.rename(file)
