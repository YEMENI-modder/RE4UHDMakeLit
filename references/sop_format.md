# SOP (LIT Tool Data.txt) mapping
Main: ColorTone_R/G/B/A = bytes 0-3; LightCount = u32@4; Offset[a..b] = little-endian value of bytes a..b (shown as 0x..); Offset[44]=FocusLevel byte, [46]=FocusMode, MotionBlur=byte 47, OtherModelsLighting=byte 64, LeonAshleyLighting=byte 65.
Entry: Category=byte0, Type=1, SubType=2, ModelReach=3, Position_X/Y/Z f32 @4/8/12, Range f32 @16, Color_R/G/B/A @20-23, Intensity f32 @24, Offset[28..31] = Parent/Subgroup/Attributes/Priority (0x03000001 = Leon, prio 3), PopInType6 @32 (ETS id / part), PopInType2_Position_X2/Y2/Z2 @44/48/52 = direction floats (hex), Range2 @56 = cone degrees (hex float, 15deg = 0x41700000), PopInType3 @60 (hex float, 4096 = 0x45800000).
Unverified: lines after Offset[124..127] in a real LIT Tool Data.txt.
