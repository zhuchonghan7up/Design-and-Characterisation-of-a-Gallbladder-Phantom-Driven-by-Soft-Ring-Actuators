"""Exercise 5: the model is a data file; count its parts, triangles and parts per tube."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from model_data import Assembly


def main():
    model = Assembly(Path(__file__).resolve().parents[1]/'assets/GallbladderDT.glb')
    print('Total parts:',len(model.parts))
    print('Total triangles:',sum(len(p.indices)//3 for p in model.parts))
    for channel in range(4):
        print(f'Tube {channel+1} parts:',sum(p.channel==channel for p in model.parts))
    p = model.parts[0]
    print('First vertex of the first part:',p.vertices[0])
    model.deform('S',[.8]*4,30)
    print('After illustrative deformation:',p.current[0])
    model.deform('I',[0]*4)
    print('After reset:',p.current[0])


if __name__=='__main__':main()
