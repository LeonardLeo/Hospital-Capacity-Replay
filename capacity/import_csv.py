"""Import reviewed, normalized adult general and acute bed observations."""
import argparse
from contextlib import closing
from .core import connect,ingest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv');p.add_argument('--db',default='capacity.sqlite');p.add_argument('--release',required=True);p.add_argument('--published-on',help='Verified release date; omit if unknown');p.add_argument('--source',required=True)
    a=p.parse_args()
    with closing(connect(a.db)) as db:
        print('Imported',ingest(db,a.csv,a.release,a.published_on,a.source,'official-normalized'),'rows')
if __name__=='__main__':main()
