"""Map Fantrax college football team codes to schools in data/cbb/teams.json
and write the football chip table to data/cfb/teams.json."""
import json, pathlib
FX = {'AF':'Air Force','Akr':'Akron','App':'App State','Ariz':'Arizona','Ark':'Arkansas','Army':'Army','Aub':'Auburn',
'AzSt':'Arizona State','BC':'Boston College','BGSU':'Bowling Green','BYU':'BYU','Bama':'Alabama','Bayl':'Baylor','Boise':'Boise State',
'Buff':'Buffalo','C Mi':'Central Michigan','Cal':'California','Cin':'Cincinnati','Clem':'Clemson','ColSt':'Colorado State','Colo':'Colorado',
'Duke':'Duke','E Mi':'Eastern Michigan','ECU':'East Carolina','FLInt':'Florida International','FlAtl':'Florida Atlantic','Fla':'Florida',
'FlaSt':'Florida State','Fres':'Fresno State','GaSo':'Georgia Southern','Hou':'Houston','IASt':'Iowa State','Ill':'Illinois','Ind':'Indiana',
'Iowa':'Iowa','JMU':'James Madison','JacSt':'Jacksonville State','K St':'Kansas State','KY':'Kentucky','Kan':'Kansas','KennSt':'Kennesaw State',
'Kent':'Kent State','LSU':'LSU','LT':'Louisiana Tech','Lib':'Liberty','Lou':'Louisville','MSU':'Michigan State','Marsh':'Marshall','Mem':'Memphis',
'MiaFL':'Miami','MiaOH':'Miami (OH)','MidTN':'Middle Tennessee','Miss':'Ole Miss','MissSt':'Mississippi State','Mizzou':'Missouri',
'MoSt':'Missouri State','NCSt':'NC State','ND':'Notre Dame','NDSU':'North Dakota State','NEV':'Nevada','NIU':'Northern Illinois','NM':'New Mexico',
'NMS':'New Mexico State','NW':'Northwestern','Navy':'Navy','Neb':'Nebraska','NorTx':'North Texas','OD':'Old Dominion','OSU':'Ohio State',
'OkSt':'Oklahoma State','Okla':'Oklahoma','OreSt':'Oregon State','Oreg':'Oregon','PSU':'Penn State','Pitt':'Pittsburgh','Rut':'Rutgers',
'SCar':'South Carolina','SMU':'SMU','SMiss':'Southern Miss','SoAl':'South Alabama','SoFL':'South Florida','Stan':'Stanford','Syr':'Syracuse',
'TCU':'TCU','Tem':'Temple','Tenn':'Tennessee','Tex':'Texas','Toled':'Toledo','Tuls':'Tulsa','TxSt':'Texas State','TxTch':'Texas Tech',
'UCLA':'UCLA','UConn':'UConn','UD':'Delaware','UGA':'Georgia','ULLaf':'Louisiana','ULMon':'UL Monroe','UNC':'North Carolina','UNLV':'UNLV',
'USC':'USC','UTSA':'UTSA','UVA':'Virginia','UtSt':'Utah State','Utah':'Utah','VaTec':'Virginia Tech','WVU':'West Virginia','WaSt':'Washington State',
'Wake':'Wake Forest','WestMI':'Western Michigan','Wisc':'Wisconsin','Wyo':'Wyoming'}
def build(root):
    root=pathlib.Path(root); T=json.load(open(root/'data/cbb/teams.json'))['teams']
    miss=[c for c,s in FX.items() if s not in T]
    out={c:T[s] for c,s in FX.items() if s in T}
    json.dump({'source':'Fantrax codes mapped to data/cbb/teams.json','teams':out},open(root/'data/cfb/teams.json','w'),separators=(',',':'))
    return miss
if __name__=='__main__':
    print('missing:',build(pathlib.Path(__file__).resolve().parent.parent))
