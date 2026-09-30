"""Build the checked-in JSON schemas from compact, closed object definitions."""
from pathlib import Path
from common import VIEWS, write_json


def obj(**fields):
    return {'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}


def arr(item, minimum=0):
    return {'type':'array','items':item,'minItems':minimum}


TEXT={'type':'string','minLength':1}
HASH={'type':'string','pattern':'^[0-9a-f]{64}$'}
NUM={'type':'number'}
POS={'type':'integer','minimum':1}
ROW={'type':'number','minimum':0}
FILE=obj(path=TEXT,sha256=HASH)
POINT={'type':'array','items':ROW,'minItems':2,'maxItems':2}
BOX={'type':'array','items':{'type':'integer','minimum':0},'minItems':4,'maxItems':4}
APPROVAL=obj(reviewer={'const':'Nick'},words=TEXT,date={'type':'string','format':'date-time'},
             source=TEXT,artifactDigest=HASH)
NULL_APPROVAL={'oneOf':[{'type':'null'},APPROVAL]}
REVIEW=obj(status={'enum':['pass','fail','blocked']},reviewer=TEXT,notes=TEXT)
LANDMARK={'oneOf':[obj(visibility={'const':'visible'},row=ROW),
                    obj(visibility={'const':'occluded'},occluder=TEXT,reason=TEXT)]}
PART={'oneOf':[obj(visibility={'const':'visible'},point=POINT),
               obj(visibility={'const':'occluded'},occluder=TEXT,reason=TEXT)]}
NAMED_LANDMARKS={'type':'object','additionalProperties':LANDMARK,'minProperties':1}
NAMED_PARTS={'type':'object','additionalProperties':PART,'minProperties':1}
VIEW=obj(name={'enum':list(VIEWS)},angle={'enum':list(VIEWS.values())},
         image=FILE,mask=FILE,occupancy=FILE,geometry=FILE,rawImage=FILE,
         maskSettings=obj(mode={'enum':['white','alpha']},background=POS,feature=POS,surfaceBoxes=arr(BOX)),
         generationId=TEXT,bodyAxisX=ROW,landmarks=NAMED_LANDMARKS,parts=NAMED_PARTS,
         reviews=obj(pose=REVIEW,rendering=REVIEW,maskDerivation=REVIEW,parts=REVIEW))
GENERATION=obj(id=TEXT,tool={'const':'image_gen.imagegen'},model={'type':['string','null']},
               seed={'type':['integer','null']},unavailableMetadata=TEXT,
               date={'type':'string','format':'date-time'},prompt=TEXT,
               inputFiles=arr(FILE,1),output=FILE,billingRoute={'const':'Codex subscription'})
FEATURE=obj(id=TEXT,point=POINT,box=BOX,interpretation={'enum':['exact','abstract-eyes']})
INVENTORY=obj(schemaVersion={'const':1},species=TEXT,sourceSvg=FILE,reading=FILE,
              referenceImage=FILE,referenceOccupancy=FILE,referenceFeatures=FILE,
              referenceSettings=obj(mode={'enum':['white','alpha']},background=POS,feature=POS,surfaceBoxes=arr(BOX)),
              requiredLandmarks=arr(TEXT,1),partIds=arr(TEXT,1),features=arr(FEATURE,1),
              eyeException={'oneOf':[{'type':'null'},obj(featureIds=arr(TEXT,1),approval=APPROVAL)]},
              review=REVIEW)
ANNOTATIONS=obj(schemaVersion={'const':1},sourceInventory=FILE,
                frontFeatures=arr(obj(id=TEXT,point=POINT,visible={'const':True},notes=TEXT),1),
                sourceCoverageReview=REVIEW,backProjectionReview=REVIEW)
VIEWS_SCHEMA=arr(VIEW,6)
VIEWS_SCHEMA['maxItems']=6
VIEWS_SCHEMA['allOf']=[{'contains':{'properties':{'name':{'const':n}}},'minContains':1,'maxContains':1} for n in VIEWS]
MANIFEST=obj(schemaVersion={'const':1},species=TEXT,candidateId=TEXT,
             status={'enum':['working','rejected','reviewable','approved']},
             canvas=obj(width=POS,height=POS,groundRow=ROW,figureHeight=POS),
             sources=arr(FILE,1),reading=obj(file=FILE,approval=APPROVAL),
             sourceInventory=FILE,annotations=FILE,generations=arr(GENERATION,1),
             processing=obj(toolFiles=arr(FILE,1),runtime=TEXT,dependencies=TEXT,notes=TEXT),
             views=VIEWS_SCHEMA,checks={'oneOf':[{'type':'null'},FILE]},approval=NULL_APPROVAL)


def main():
    for name,schema in [('manifest',MANIFEST),('source-inventory',INVENTORY),('annotations',ANNOTATIONS)]:
        write_json(Path(__file__).parent/f'{name}.schema.json',
                   {'$schema':'https://json-schema.org/draft/2020-12/schema',**schema})


if __name__=='__main__': main()
