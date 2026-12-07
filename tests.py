import unittest
from analysis_engine import recommend_lineup, recommend_bench, recommend_training, rank_youth

class EngineTests(unittest.TestCase):
    def setUp(self):
        roles=[("GK","GK",87),("LB","LB",81),("CB1","CB",83),("CB2","CB",80),("RB","RB",79),("DM1","CDM",84),("DM2","CDM",81),("LM","LM",83),("CAM","CAM",79),("RM","RM",85),("ST","ST",79),("CB3","CB",75),("CM","CM",80),("ST2","ST",73)]
        self.roster=[]
        for i,(name,pos,ovr) in enumerate(roles):
            self.roster.append({"player_id":str(i),"name":name,"position":pos,"database_overall":str(ovr),"potential":"85","stamina":"80"})
    def test_xi_has_eleven_unique_players(self):
        xi=recommend_lineup(self.roster)
        self.assertEqual(len(xi),11)
        self.assertEqual(len({p['player_id'] for p in xi}),11)
    def test_bench_unique(self):
        xi=recommend_lineup(self.roster); bench=recommend_bench(self.roster,xi,7)
        self.assertEqual(len({p['player_id'] for p in xi+bench}),len(xi+bench))
    def test_training_covers_roster(self):
        self.assertEqual(len(recommend_training(self.roster)),len(self.roster))
    def test_youth_ranking(self):
        res=rank_youth([{"name":"High","age":"16","overall":"60","potential_min":"85","potential_max":"92"},{"name":"Low","age":"17","overall":"60","potential_min":"65","potential_max":"72"}])
        self.assertEqual(res[0]['name'],'High')

if __name__=='__main__': unittest.main()
