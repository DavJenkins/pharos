#!/usr/bin/env python3
"""Private reference maintenance and validated backup/recovery; no public exports."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services import personal_reference as library

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('check');sub.add_parser('initialize')
    for name in ('backup','restore'):sub.add_parser(name).add_argument('file',type=Path)
    args=parser.parse_args()
    if args.action=='check':library.maintain()
    elif args.action=='initialize':library.initialize()
    elif args.action=='backup':library.backup(args.file);print('Private reference backup saved; keep it outside public shares.')
    else:print(library.restore(args.file)['message'])

if __name__=='__main__':main()
