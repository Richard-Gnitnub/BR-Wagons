"""Refine conservative Mesh intersection flags using actual triangle faces.

FreeCAD Mesh's single-precision detector flags nearby tiny cylinder-cap rims.
For every candidate pair, this routine independently intersects the two actual
STL triangles as planar OCCT faces, with their unmodified stored coordinates.
It never repairs or smooths the mesh and does not discard a confirmed contact.
"""
import Part

def audit(mesh):
    candidates=mesh.getSelfIntersections()
    if not candidates:return {'raw_flag':False,'candidate_pairs':0,'unique_pairs_checked':0,'confirmed_pairs':[],'status':'PASS'}
    verts,facets=mesh.Topology;faces={};confirmed=[];pairs=sorted({tuple(sorted((int(c[0]),int(c[1])))) for c in candidates})
    def face(i):
        if i not in faces:
            points=[verts[k] for k in facets[i]]
            faces[i]=Part.Face(Part.makePolygon(points+[points[0]]))
        return faces[i]
    for i,j in pairs:
        common=face(i).common(face(j))
        # Any actual common topology is retained as a failure for investigation.
        if common.Vertexes or common.Edges or common.Faces:
            confirmed.append({'facets':[i,j],'vertices':len(common.Vertexes),'edges':len(common.Edges),'faces':len(common.Faces),'common_edge_length_mm':sum(e.Length for e in common.Edges),'common_area_mm2':common.Area})
    return {'raw_flag':True,'candidate_pairs':len(candidates),'unique_pairs_checked':len(pairs),'confirmed_pairs':confirmed,'status':'FAIL' if confirmed else 'PASS','method':'Actual stored STL triangle coordinates converted to two planar OCCT faces per candidate; all common vertices/edges/faces counted. No coordinates or mesh topology changed.','precision_note':'OCCT face construction uses its native modelling tolerance (approximately1e-7mm); this is a refined candidate test, not an independent all-pairs search.'}
