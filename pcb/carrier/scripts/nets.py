from cad import kicad_sch
sch = kicad_sch.read("carrier.kicad_sch")
for net in sorted(sch.nets, key=lambda n: n.name):
    print(net.name, sorted(f"{p.ref}.{p.number}" for p in net.pins))
print(sorted((s.ref, s.value, s.footprint) for s in sch.symbols))
