"""Lesson 8 (advanced): read this project's GLB, keep the assembly transforms and compute the illustrative deformation.
Only the uncompressed, indexed triangle meshes used by this asset are supported. It is not a general CAD converter.
"""
import json
import struct
from dataclasses import dataclass
from pathlib import Path
import numpy as np


@dataclass
class Part:
    name: str
    channel: int | None
    vertices: np.ndarray
    normals: np.ndarray
    indices: np.ndarray
    color: tuple
    deltas: np.ndarray | None = None
    current: np.ndarray | None = None


def rotation(axis, angle):
    a = np.deg2rad(angle)
    c, s = np.cos(a), np.sin(a)
    return np.array([[[1,0,0],[0,c,-s],[0,s,c]],
                     [[c,0,s],[0,1,0],[-s,0,c]],
                     [[c,-s,0],[s,c,0],[0,0,1]]][axis], dtype=np.float32)


def node_matrix(node):
    if 'matrix' in node:
        return np.array(node['matrix']).reshape(4,4).T
    x,y,z,w = node.get('rotation', [0,0,0,1])
    r = np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                  [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                  [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    out = np.eye(4)
    out[:3,:3] = r @ np.diag(node.get('scale',[1,1,1]))
    out[:3,3] = node.get('translation',[0,0,0])
    return out


class Assembly:
    def __init__(self, path):
        blob = Path(path).read_bytes()
        magic, version, size = struct.unpack_from('<4sII', blob)
        if magic != b'glTF' or version != 2 or size != len(blob):
            raise ValueError('Invalid GLB header')
        chunks, offset = {}, 12
        while offset < len(blob):
            length, kind = struct.unpack_from('<II', blob, offset)
            chunks[kind] = blob[offset+8:offset+8+length]
            offset += length+8
        doc, binary = json.loads(chunks[0x4E4F534A]), chunks[0x004E4942]
        def accessor(index):
            a = doc['accessors'][index]
            if 'sparse' in a:
                raise ValueError('Sparse accessors are not supported')
            view = doc['bufferViews'][a['bufferView']]
            dtype = np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
            columns = {'VEC3':3, 'SCALAR':1}[a['type']]
            start = view.get('byteOffset',0)+a.get('byteOffset',0)
            stride = view.get('byteStride',dtype.itemsize*columns)
            return np.ndarray((a['count'], columns),dtype,buffer=binary,offset=start,
                              strides=(stride,dtype.itemsize)).copy()
        mapping = json.loads(Path(path).with_name('tube-mapping.json').read_text(encoding='utf-8'))
        groups = {x['group']: i for i,x in enumerate(mapping['channels'])}
        self.parts = []
        def visit(index, parent, channel=None):
            node = doc['nodes'][index]
            channel = groups.get(node.get('name'),channel)
            matrix = parent @ node_matrix(node)
            if 'mesh' in node:
                for primitive in doc['meshes'][node['mesh']]['primitives']:
                    if primitive.get('mode',4) != 4:
                        raise ValueError('Only triangle meshes are supported')
                    p = accessor(primitive['attributes']['POSITION'])
                    n = accessor(primitive['attributes']['NORMAL'])
                    p = p @ matrix[:3,:3].T + matrix[:3,3]
                    n = n @ np.linalg.inv(matrix[:3,:3])
                    n /= np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
                    indices = accessor(primitive['indices']).ravel().astype(np.uint32)
                    if indices.max() >= len(p) or len(indices)%3:
                        raise ValueError('Invalid triangle indices')
                    mat = doc.get('materials',[])
                    color = (1,1,1,1) if 'material' not in primitive else tuple(
                        mat[primitive['material']].get('pbrMetallicRoughness',{}).get('baseColorFactor',[1]*4))
                    self.parts.append(Part(node.get('name','Part'),channel,
                         np.ascontiguousarray(p,dtype=np.float32),np.ascontiguousarray(n,dtype=np.float32),indices,color))
            for child in node.get('children',[]):
                visit(child,matrix,channel)
        for node in doc['scenes'][doc.get('scene',0)]['nodes']:
            visit(node,np.eye(4))
        for channel in range(4):
            if sum(p.channel == channel for p in self.parts) != 40:
                raise ValueError(f'Tube {channel+1} must contain 40 parts')
        points = np.concatenate([p.vertices for p in self.parts])
        size = np.ptp(points,axis=0)
        orient = rotation(2,90) if np.argmax(size)==0 else rotation(0,-90) if np.argmax(size)==2 else np.eye(3)
        orient = rotation(2,37) @ rotation(0,-90) @ rotation(2,-90) @ orient
        for p in self.parts:
            p.vertices = np.ascontiguousarray(p.vertices @ orient.T,dtype=np.float32)
            p.normals = np.ascontiguousarray(p.normals @ orient.T,dtype=np.float32)
        points = np.concatenate([p.vertices for p in self.parts])
        lo, hi = points.min(axis=0),points.max(axis=0)
        center, scale = (lo+hi)/2, float(np.linalg.norm(hi-lo)/2)
        # Normalise units so the bounding sphere has a radius of about 1; shape and assembly relations are kept.
        for p in self.parts:
            p.vertices = np.ascontiguousarray((p.vertices-center)/scale)
        points = np.concatenate([p.vertices for p in self.parts])
        self.lo, self.hi = points.min(axis=0),points.max(axis=0)
        centers = []
        for i in range(4):
            ps = np.concatenate([p.vertices for p in self.parts if p.channel==i])
            centers.append((ps.min(axis=0)+ps.max(axis=0))/2)
        self.anchors = np.array(centers)
        self.prepare_deformation()

    def prepare_deformation(self):
        length = self.hi[0]-self.lo[0]
        mid = (self.hi+self.lo)/2
        centers = self.anchors[:,0]
        spacing = max(abs((centers[3]-centers[0])/3),1e-6)
        for part in self.parts:
            p = part.vertices
            u = np.clip((self.hi[0]-p[:,0])/length,0,1)
            weight = np.sin(u*np.pi/2)
            tonic = p.copy()
            tonic[:,0] += length*.04*u
            tonic[:,1] = mid[1]+(p[:,1]-mid[1])*(1-.18*weight)+length*.018*np.sin(np.pi*u)
            tonic[:,2] = mid[2]+(p[:,2]-mid[2])*(1-.14*weight)
            weights = np.exp(-.5*((p[:,0,None]-centers)/(spacing*.65))**2)
            weights /= np.maximum(1,weights.sum(axis=1,keepdims=True))
            deltas = [tonic-p]
            for i in range(4):
                w = weights[:,i]
                delta = np.zeros_like(p)
                delta[:,0] = -(p[:,0]-centers[i])*.05*w
                delta[:,1] = -(p[:,1]-mid[1])*.22*w
                delta[:,2] = -(p[:,2]-mid[2])*.18*w
                deltas.append(delta)
            part.deltas = np.ascontiguousarray(deltas,dtype=np.float32)
            part.current = p.copy()
        # Label anchors are tied to real vertices, so they move with the model as it deforms.
        self.anchor_indices = []
        for i, target in enumerate(self.anchors):
            candidates = []
            for j, p in enumerate(self.parts):
                if p.channel == i:
                    dist = ((p.vertices-target)**2).sum(axis=1)
                    k = int(dist.argmin())
                    candidates.append((float(dist[k]),j,k))
            _,j,k = min(candidates)
            self.anchor_indices.append((j,k))

    def deform(self, mode, levels, reference=30):
        amplitude = {25:.65,30:.82,35:1.0}[reference]*.70
        amounts = np.zeros(5,dtype=np.float32)
        if mode == 'S':
            amounts[0] = sum(levels)/4*amplitude*3
        elif mode in ('P','G','N'):
            amounts[1:] = np.array(levels)*amplitude*(2 if mode=='P' else 1)
        for part in self.parts:
            # einsum is NumPy's batched weighted sum, so no per-vertex Python loop is needed.
            part.current[:] = part.vertices + np.einsum('i,ijk->jk',amounts,part.deltas)
        return amounts

    def current_anchors(self):
        return np.array([self.parts[j].current[k] for j,k in self.anchor_indices])
