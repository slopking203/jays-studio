"""Joints of the cat in the standing pose, and which joint each bone hangs from. Shared by the weights and by cat.js."""
from shape import FL, HL, TAIL
SPINE = [("hips", (0,.224,-.122)), ("sp1", (0,.226,-.080)), ("sp2", (0,.225,-.040)), ("sp3", (0,.222,.000)), ("sp4", (0,.220,.038)), ("chest", (0,.222,.076)),
 ("neck1", (0,.236,.122)), ("neck2", (0,.255,.152)), ("neck3", (0,.275,.179)), ("head", (0,.293,.203))]
TRUNK = 6                                                      # the first six carry the trunk
BONES = [(n, p, SPINE[i + 1][1] if i < 9 else (0,.303,.268)) for i, (n, p) in enumerate(SPINE)]
for i in range(8): BONES.append(("tail%d"%i, tuple(TAIL[i]), tuple(TAIL[i+1])))
for s,k in (("L",1),("R",-1)):
    f=lambda p:(p[0]*k,p[1],p[2])
    BONES += [("scap"+s,f(FL["sh"]),f(FL["pt"])),("uarm"+s,f(FL["pt"]),f(FL["el"])),("farm"+s,f(FL["el"]),f(FL["wr"])),("fpaw"+s,f(FL["wr"]),(FL["pw"][0]*k,.012,FL["pw"][2])),
      ("thigh"+s,f(HL["hp"]),f(HL["kn"])),("shin"+s,f(HL["kn"]),f(HL["hk"])),("meta"+s,f(HL["hk"]),f(HL["bl"])),("toes"+s,f(HL["bl"]),(HL["bl"][0]*k,.009,-.120)),
      ("ear"+s,(.0275*k,.334,.213),(.0445*k,.3745,.209))]
for s,k in (("L",1),("R",-1)): BONES.append(("ftoe"+s,(FL["pw"][0]*k,.012,FL["pw"][2]),(FL["pw"][0]*k,.009,.128)))
if __name__=="__main__":
    print(len(BONES))
