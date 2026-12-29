procedure(oagitTestMPP(cv scenario track shell shield cut)
  let((r other hole)
    unless(cv && !cv~>shapes error("Expected an empty scratch cellview"))
    case(scenario
      ("corner"
        r = rodCreatePath(?cvId cv ?name "bend" ?layer track ?width 0.6
          ?pts list(10:0 0:0 0:6 8:6) ?endType "offset" ?netName "sig" ?choppable nil
          ?encSubPath list(
            list(?layer shell ?enclosure -0.12 ?beginOffset 0.1 ?endOffset -0.15 ?choppable t)
            list(?layer shield ?enclosure 0.08 ?netName "sig" ?choppable nil))))
      ("shield"
        r = rodCreatePath(?cvId cv ?name "bus" ?layer track ?width 0.6
          ?pts list(0:0 12:0 12:6 2:6) ?endType "flush" ?netName "sig"
          ?offsetSubPath list(
            list(?layer shield ?width 0.18 ?sep 0.25 ?justification "left" ?netName "vss")
            list(?layer shield ?width 0.16 ?sep 0.45 ?justification "right" ?netName "vdd"
                 ?beginOffset 0.05 ?endOffset 0.15))))
      ("rows"
        r = rodCreatePath(?cvId cv ?name "double" ?layer track ?width 0.8
          ?pts list(0:0 14:0 14:8) ?endType "flush" ?netName "bias"
          ?subRect list(
            list(?layer cut ?width 0.12 ?length 0.16 ?space 0.20 ?gap "minimum"
                 ?sep 0.2 ?beginSegOffset 0.1 ?endSegOffset 0.15 ?netName "bias")
            list(?layer cut ?width 0.12 ?length 0.12 ?space 0.18 ?gap "distribute"
                 ?sep -0.2 ?netName "bias"))))
      ("mixed"
        r = rodCreatePath(?cvId cv ?name "compound" ?layer track ?width 0.6
          ?pts list(0:0 10:0 10:6 3:6) ?endType "flush" ?choppable nil ?netName "data"
          ?offsetSubPath list(list(?layer shield ?width 0.14 ?sep 0.35 ?justification "left"
                                   ?netName "shield" ?choppable t))
          ?encSubPath list(list(?layer shell ?enclosure -0.1 ?beginOffset -0.1 ?endOffset 0.2 ?choppable t))
          ?subRect list(list(?layer cut ?width 0.12 ?length 0.16 ?gap "distribute"
                             ?space 0.18 ?choppable t ?netName "data")))
        foreach(hole list(list(4:0 5:0) list(10:3 10:5))
          unless(rodAddMPPChopHole(r hole) error("Failed to chop"))))
      ("twins"
        r = rodCreatePath(?cvId cv ?name "first" ?layer track ?width 0.4 ?pts list(0:0 8:0)
          ?subRect list(list(?layer cut ?width 0.1 ?length 0.1 ?space 0.3)))
        other = rodCreatePath(?cvId cv ?name "second" ?layer track ?width 0.4 ?pts list(0:2 8:2)
          ?subRect list(list(?layer cut ?width 0.1 ?length 0.1 ?space 0.3)))
        unless(other && dbCreateRect(cv cut car(r~>subShapes)~>bBox) error("Missing standalone copy")))
      ("variable"
        r = rodCreatePath(?cvId cv ?name "ext" ?layer track ?width 0.4 ?pts list(0:0 8:0)
          ?endType "variable" ?beginExt 0.1 ?endExt 0.3
          ?encSubPath list(list(?layer shell ?enclosure -0.1))))
      ("aligned"
        r = rodCreatePath(?cvId cv ?name "locked" ?layer track ?width 0.6 ?pts list(0:0 8:0)
          ?encSubPath list(list(?layer shell ?enclosure -0.1)))
        other = rodCreateRect(?cvId cv ?name "anchor" ?layer shield ?width 2.0 ?length 1.0 ?origin 10:5)
        rodAlign(?alignObj r ?alignHandle "centerCenter" ?refObj other ?refHandle "centerCenter" ?maintain t)
        unless(r~>align error("No alignment")))
      (t error("Unknown test case")))
    unless(r && r~>subShapes error("No MPP created"))
    r
  )
)
