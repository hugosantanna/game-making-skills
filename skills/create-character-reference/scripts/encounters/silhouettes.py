"""Small, self-contained SVG shape studies for the three enemy body plans."""

import random
import re


def _mix(a, b, t):
    return "#" + "".join(f"{round(int(a[i:i+2],16)*(1-t) + int(b[i:i+2],16)*t):02x}"
                         for i in (1, 3, 5))


class _Study:
    def __init__(self, spec):
        base, plate, signal = spec["palette"]
        if not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in (base, plate, signal)):
            raise ValueError("Expected three hexadecimal colours.")
        ink = _mix(base, "#050e1b", .73)
        self.paint = dict(ink=ink, shade=_mix(base, ink, .54), hide=base,
                          skin=_mix(base, plate, .34), rim=_mix(plate, ink, .38),
                          plate=plate, light=_mix(plate, "#fff7dd", .47),
                          signal=signal, hot=_mix(signal, "#fffbe6", .71),
                          red=_mix(signal, ink, .44))
        self.rng = random.Random(spec["seed"])
        self.elements = []

    def p(self, color, path, outline=0):
        edge = f' stroke="{self.paint["ink"]}" stroke-width="{outline}"' if outline else ""
        self.elements.append(f'<path fill="{self.paint[color]}" d="{path}"{edge}/>')

    def joint(self, x, y, angle=0, size=1):
        self.elements.append(f'<g transform="translate({x} {y}) rotate({angle}) scale({size})">')

    def end(self):
        self.elements.append('</g>')

    def eye(self, x, y, angle, size=1):
        self.joint(x, y, angle, size)
        self.p("ink", "M-11 0Q-5 -10 11 -2Q4 7 -5 5Z")
        self.p("signal", "M-8 -1Q-3 -5 7 -2Q-1 5 -8 -1Z")
        self.p("hot", "M-4 -2L0 -3L-2 2Z")
        self.end()

    def sac(self, x, y, angle, size):
        self.joint(x, y, angle, size)
        self.p("ink", "M-12 -15L-2 -22L11 -15L16 -1L9 13L-1 20L-11 11L-15 -2Z", 2)
        self.p("red", "M-9 -13L0 -18L10 -11L11 2L5 13L0 16L-8 10L-12 -2Z")
        self.p("signal", "M-8 -10L0 -16L7 -9L9 0L2 11L-5 9L-9 -1Z")
        self.p("hot", "M-6 -8L0 -12L-2 -4L-7 0ZM-3 0L2 -3L0 6Z")
        self.p("shade", "M-18 -6L-8 -5L-1 -2L-16 -2ZM17 3L8 5L2 10L12 8Z")
        self.end()

    def marks(self, x, y, angle, n, step, color="light"):
        """Bands of narrow, broken ridges follow the local anatomical plane."""
        self.joint(x, y, angle)
        for i in range(n):
            length = self.rng.randint(4,12)
            self.p(color, f"M{i*step} {self.rng.randint(-2,2)}l2 1l-4 {length}Z")
        self.end()


def _stalker(f):
    p = f.p
    f.elements.append('<ellipse cx="224" cy="278" rx="182" ry="12" fill-opacity=".11"/>')
    # Far legs and the counterweight.
    p("shade", "M122 162L158 174L123 217L83 254L78 264L53 264L58 253L68 250L98 208Z", 3)
    p("rim", "M107 212L121 209L84 249L90 234Z")
    p("ink", "M298 169L314 192L295 221L326 241L301 263L270 263L281 252L294 251L300 244L266 224L262 194Z", 2)
    p("skin", "M279 207L293 213L281 223L312 242L273 227Z")
    p("hide", "M284 154Q352 105 388 126Q427 143 435 100L445 85Q449 154 402 150Q354 142 316 172Z", 3)
    p("skin", "M306 147Q360 112 393 131Q429 148 440 110Q432 158 382 136Q351 128 306 157Z")
    p("plate", "M422 126Q434 118 420 92L445 101L458 62Q465 112 436 130Z", 2.5)
    p("light", "M445 101L458 62L451 108L430 99Z")
    for i in range(6):
        f.joint(323 + 17*i, (132,126,123,124,129,134)[i], (-20,-12,-5,8,13,8)[i])
        p("rim", "M-6 1L5 -6L9 3L0 11Z", 1.5)
        p("plate", "M-6 0L5 -6L9 3L-2 3Z")
        f.end()
    # Back ridge, barrel, hollow waist and flank.
    p("hide", "M89 149L143 117L203 120Q234 142 270 131L299 126L330 141L336 174L308 195L282 192Q247 171 217 192L182 215L141 216L104 195L82 180Z", 3.4)
    p("shade", "M124 169L191 184L231 163L270 163L300 190Q248 174 213 197L178 214L138 213Z")
    p("skin", "M107 152L157 132L225 148L264 137L235 161L193 171L141 141Z")
    p("rim", "M189 151L220 153L203 183L201 164L181 158ZM222 153L242 149L223 174L227 158Z")
    p("plate", "M272 134L295 118L323 126L339 148L310 143L298 152Z", 2)
    p("light", "M273 134L295 118L323 126L301 125Z")
    p("hide", "M297 157Q332 137 338 171L312 210L361 233L355 265L349 275L305 276L311 265L335 260L337 244L283 225L273 212Z", 3)
    p("skin", "M302 152L324 159L328 180L302 210L334 231L284 216Z")
    p("shade", "M284 217L344 239L343 267L318 275L348 275L355 255L352 238Z")
    p("plate", "M313 155L338 153L348 166L323 191L302 191L320 169Z", 2)
    p("rim", "M323 191L320 169L343 165Z")
    p("plate", "M336 225L366 229L354 253L347 238Z", 2)
    p("light", "M305 276L312 267L320 267L316 276ZM320 276L327 266L334 267L331 276Z")
    f.marks(321,155,7,3,6)
    # Foreleg. The far paw reaches forward while the near leg bears weight.
    p("hide", "M151 145L186 162L169 200L166 221L142 266L145 277L93 277L104 266L121 262L133 217L123 184Z", 3)
    p("skin", "M125 183L151 162L159 195L146 219L128 260L137 217Z")
    p("plate", "M132 208L168 207L150 239L132 244L138 220Z", 2)
    p("rim", "M148 215L168 207L150 239L132 244Z")
    p("light", "M94 277L102 268L113 267L107 277ZM112 277L119 266L127 267L122 277Z")
    for i in range(6):
        f.joint(257-i*19, (133,130,126,120,114,110)[i], -5-i*2, 0.68+.075*i)
        h = f.rng.randint(13,22)
        p("rim", f"M-10 6L-3 -6L21 -{h}L16 3L-2 21Z", 2)
        p("plate", f"M-10 6L-3 -6L21 -{h}L4 3Z")
        f.end()
    p("plate", "M104 136L147 107L183 114L206 142L180 139L177 171L153 196L147 162L119 174Z", 3)
    p("light", "M107 135L147 107L183 114L150 116Z")
    p("rim", "M144 140L180 139L177 171L153 196L164 164Z")
    f.marks(143,121,-13,5,6)
    # Narrow muzzle, two swept horns, recurved teeth.
    p("rim", "M70 143L79 109L151 61L113 108L101 145Z", 2.6)
    p("light", "M79 109L151 61L97 109L83 132Z")
    p("hide", "M31 175L57 155L84 129L129 135L132 163L102 191L69 202L37 201L42 191Z", 3)
    p("ink", "M38 186L96 170L75 195L43 198Z")
    p("light", "M49 183L59 181L53 201ZM72 177L79 176L72 188ZM84 175L90 173L86 183Z")
    p("skin", "M39 175L57 154L86 149L71 165L48 177Z")
    p("ink", "M29 175L49 170L45 182L32 186Z")
    p("plate", "M53 154L77 131L113 121L131 142L105 147L88 169L91 150Z", 2)
    p("light", "M54 153L77 131L113 121L102 131L72 141Z")
    p("plate", "M90 135L112 103L199 70L141 108L115 145Z", 2.6)
    p("light", "M92 134L112 103L199 70L119 110Z")
    p("rim", "M105 137L126 114L160 94L140 109L115 145Z")
    f.marks(120,103,-23,4,7,"rim")
    p("skin", "M103 159L139 145L121 170L97 178Z", 1.5)
    f.eye(76,155,-12)
    return {"throat": (106,186,41,.83), "back": (216,132,83,.8), "chest": (145,188,-9,.83)}


def _brute(f):
    p = f.p
    f.elements.append('<ellipse cx="238" cy="293" rx="170" ry="11" fill-opacity=".11"/>')
    # Two bent legs roll out from under a battlement of heavy shell.
    p("shade", "M178 164L221 180L208 223L169 250L164 273L174 287L95 287L103 272L129 264L128 227Z", 3.1)
    p("hide", "M187 190L198 213L151 243L145 265L128 265L130 230Z")
    p("rim", "M130 219L166 228L163 260L138 248L122 235Z", 2.7)
    p("plate", "M130 219L166 228L137 235L122 235Z")
    p("skin", "M97 287L105 273L124 272L119 285ZM122 286L130 271L145 272L141 286Z")
    p("hide", "M204 187L248 165L302 213L312 271L335 286L331 297L243 297L246 285L267 276L260 250L226 225Z", 3.2)
    p("skin", "M211 191L245 180L277 216L267 240L234 219Z")
    p("shade", "M265 223L294 226L303 271L328 286L276 275Z")
    p("plate", "M251 217L285 213L304 232L299 254L270 252L250 238Z", 2.8)
    p("rim", "M252 238L289 230L302 232L297 254L270 251Z")
    p("light", "M252 218L285 214L277 222L252 224ZM242 296L249 284L266 285L263 297ZM268 296L274 284L287 285L288 296Z")
    f.marks(260,227,-14,4,7)
    # The far arm, bent and ready to sweep.
    p("shade", "M160 91L108 109L70 170L76 199L58 234L58 252L97 261L132 218L115 182L166 151Z", 3)
    p("rim", "M106 111L144 90L124 138L95 168L72 161Z", 2.2)
    p("plate", "M105 112L143 92L122 110L82 154Z")
    p("plate", "M75 174L114 170L124 197L100 224L62 216Z", 2.4)
    p("rim", "M113 175L124 197L99 225L61 216L86 203Z")
    p("hide", "M60 221L104 226L109 245L95 270L69 267L47 252Z", 2.5)
    f.marks(58,238,12,4,10,"shade")
    p("light", "M45 252L57 253L62 269ZM60 258L72 258L76 274ZM77 259L91 255L87 272Z")
    # Torso, jutting scapulae, broad low chest and raised dorsal fins.
    p("hide", "M112 110L137 72L197 50L277 54L337 99L304 149L270 197L218 217L166 198L145 155Z", 3.4)
    p("shade", "M143 143L200 164L264 134L297 151L264 193L217 216L165 197Z")
    p("skin", "M161 183L201 171L257 158L247 177L201 190ZM191 196L238 184L222 206Z")
    for x,y,a,s in ((162,79,-18,.8),(194,63,0,.9),(233,57,12,1),(269,65,23,.95),(302,75,31,.8)):
        f.joint(x,y,a,s)
        h = f.rng.randint(24,35)
        p("rim",f"M-25 15L-16 -10L22 -{h}L26 17Z",3)
        p("plate",f"M-25 15L-16 -10L22 -{h}L7 -5Z")
        f.end()
    p("plate", "M93 108L102 76L143 46L195 60L179 92L139 122Z", 3)
    p("light", "M96 103L103 77L143 46L174 54L142 58Z")
    p("rim", "M101 107L137 88L182 82L151 119Z")
    f.marks(121,78,-25,5,7)
    p("skin", "M123 126L164 100L222 120L278 91L285 125L251 151L211 167L155 144Z")
    p("plate", "M136 119L171 109L207 134L248 108L282 114L254 145L212 163L151 142Z", 2.7)
    p("rim", "M155 130L204 139L212 160L181 141ZM215 143L260 125L253 144L214 162Z")
    # Forearm separated by a deep wedge of negative space.
    p("hide", "M271 97L332 81L364 111L375 162L362 178L402 221L386 254L334 246L305 194L310 163L269 137Z", 3.2)
    p("skin", "M303 127L344 113L357 158L340 172L312 159Z")
    p("shade", "M296 127L305 120L329 165L313 193L337 231L319 224L302 190L309 166L277 142Z")
    p("plate", "M238 92L252 65L303 44L355 65L383 120L341 110L323 139L266 129Z", 3.6)
    p("light", "M238 92L252 65L303 44L350 65L301 58L271 85Z")
    p("rim", "M241 93L297 90L355 66L381 119L340 109L323 138L268 129Z")
    p("plate", "M298 91L348 78L358 102L335 97L323 125Z")
    f.marks(268,78,-18,6,8)
    f.marks(290,109,11,4,8,"skin")
    p("rim", "M320 164L373 146L389 172L377 176L415 219L388 242L344 225L312 187Z", 3)
    p("plate", "M320 164L373 146L387 171L359 166L381 196L342 189Z")
    p("light", "M321 165L371 146L363 155L337 170Z")
    p("plate", "M342 194L381 186L414 218L358 215Z", 2)
    f.marks(358,201,-8,5,7,"rim")
    p("hide", "M341 219L378 228L399 224L422 252L413 271L365 279L333 263L331 242Z", 3.2)
    p("skin", "M374 235L395 231L414 250L382 259L354 250Z")
    p("shade", "M370 239L356 266L337 263L329 253L339 231L348 250Z", 2)
    for x,y in ((358,264),(378,263),(399,258)):
        f.joint(x,y,-13)
        p("plate","M-5 -6L10 0L8 20L-3 11Z",2.1)
        p("light","M-5 -6L2 6L8 20L-3 11Z")
        f.end()
    # Slab muzzle and tusks project from beneath the shoulder line.
    p("hide", "M132 91L177 59L235 72L254 111L228 140L181 149L143 139Z", 3.2)
    p("plate", "M123 87L158 58L203 52L242 76L238 105L210 92L180 110L150 94L129 103Z", 3)
    p("light", "M126 86L158 58L203 52L218 63L172 66Z")
    p("rim", "M132 86L162 74L178 102L209 79L236 88L240 104L211 92L180 111L150 93L131 101Z")
    p("shade", "M137 115L159 104L195 110L210 129L192 145L160 146L143 134Z",2.1)
    p("ink", "M139 117L151 110L160 122ZM181 116L199 115L184 127ZM154 133L197 130L174 138Z")
    p("light", "M142 139L128 106L143 121L159 140ZM195 141L215 119L222 109L217 134L205 145Z",2)
    f.eye(149,101,12,.65)
    f.eye(210,102,-13,.95)
    return {"throat": (181,145,-5,.74), "back": (248,62,-34,.95), "chest": (219,151,5,1.05)}

def _skitter(f):
    p = f.p
    f.elements.append('<ellipse cx="239" cy="271" rx="202" ry="19" fill-opacity=".10"/>')
    # Three weight-bearing segments per side, each reaching a different depth.
    for mirror in (False,True):
        if mirror:
            f.elements.append('<g transform="translate(478 2) scale(-1 1)">')
        p("shade", "M172 123L99 77L76 79L63 143L63 203L86 158L98 100L162 153Z", 3)
        p("rim", "M148 114L90 76L108 101L158 140Z")
        p("plate", "M75 78L100 75L92 118L65 142Z", 2.2)
        p("light", "M75 78L100 75L81 87L67 130Z")
        f.marks(80,91,5,3,5,"rim")
        p("shade", "M152 148L53 120L38 134L22 183L16 239L37 215L65 149L149 174Z", 3)
        p("rim", "M144 147L61 123L82 141L137 158Z")
        p("plate","M49 115L73 128L61 164L34 196L24 189L35 149Z",2.5)
        p("light","M49 115L73 128L49 127L27 183Z")
        f.marks(45,143,23,3,5,"rim")
        p("hide", "M172 176L80 170L57 202L56 247L69 291L77 239L94 194L158 211Z", 3.2)
        p("rim", "M83 171L139 176L126 194L86 186Z")
        p("plate","M73 165L103 181L82 227L56 241L48 217Z",2.5)
        p("light","M73 165L103 181L79 177L50 218Z")
        f.marks(72,188,29,4,5,"rim")
        if mirror:
            f.end()
    p("shade", "M118 155L152 112Q218 66 278 95L338 134L349 173L310 207L259 229L217 227L161 211L132 190Z", 3.6)
    p("rim", "M150 182L194 197L228 192L257 202L305 185L293 203L238 223L181 205Z")
    # Interlocking shell layers.
    p("rim","M140 124L155 80L215 54L267 61L304 83L331 118Z",3.1)
    p("plate","M140 124L155 80L215 54L267 61L304 83L235 78Z")
    p("light","M151 92L155 80L215 54L249 59L203 68Z")
    for mirror in (False, True):
        if mirror:
            f.elements.append('<g transform="translate(473 0) scale(-1 1)">')
        p("plate","M112 144L122 107L158 89L221 78L238 100L235 157L180 176L126 173Z",3)
        p("light","M114 142L124 108L160 89L218 79L203 92L151 107Z")
        p("rim","M112 144L150 120L178 149L227 101L236 154L181 177L128 174Z")
        p("skin","M114 143L119 169L153 182L184 178L191 156L143 152Z",2.3)
        p("plate","M117 147L151 150L171 169L157 162L120 157Z")
        f.marks(141,122,-21,6,7)
        p("plate","M140 183L173 179L191 163L194 191L172 199L132 191Z",2.1)
        if mirror:
            f.end()
    p("plate","M193 110L231 88L279 111L266 160L238 183L207 154Z",3)
    p("light","M193 110L231 88L253 101L229 99L212 122L206 148Z")
    p("rim","M230 101L251 128L279 111L266 160L238 183L219 152L238 160Z")
    # Recessed mouth and needle-like inner palps.
    p("hide","M178 176L196 146L233 163L263 146L288 174L281 200L250 214L216 214L189 202Z",2.6)
    p("ink","M199 173L229 182L263 172L264 195L241 211L219 203Z")
    p("plate","M187 188L210 181L224 204L217 226L201 207ZM268 184L279 195L260 211L247 226L245 204Z",2.3)
    p("light","M198 187L209 182L217 209ZM252 205L267 186L256 203L248 221Z")
    for x,y,a,s in ((189,161,29,.59),(205,168,20,.9),(252,168,-22,.9),(270,160,-30,.62)):
        f.eye(x,y,a,s)
    # Pincers sweep around the feet. One is longer, the other more massive.
    for transform in ("translate(172 191) rotate(-4) scale(.83 .90)",
                      "translate(298 193) rotate(5) scale(-.94 1.02)"):
        f.elements.append(f'<g transform="{transform}">')
        p("hide","M30 -10L34 13L-4 52L-36 64L-48 26L-7 12Z",3)
        p("rim","M17 2L21 11L-16 38L-41 31Z")
        p("hide","M-21 21L-55 14L-82 31L-99 63L-65 93L-26 90L17 70L-26 72L-52 58L-31 45L-11 40L3 19L1 1Z",3.4)
        p("skin","M-95 64L-58 56L-28 77L10 71L-57 87Z")
        p("plate","M-99 63L-102 39L-65 11L-47 6L-15 22L-42 48L-54 58Z",2.8)
        p("light","M-101 40L-65 11L-47 6L-32 15L-64 21Z")
        p("rim","M-96 60L-46 20L-16 22L-39 46L-55 59Z")
        p("plate","M-38 41L0 2L4 21L-18 41L-21 36L-32 48Z",2.2)
        p("plate","M-40 72L-16 63L-12 70L20 67L-22 91L-55 91Z",2.4)
        p("light","M-38 73L-16 63L-12 70L20 67L-17 77Z")
        f.marks(-81,37,-20,5,7)
        f.end()
    return {"throat":(231,195,-4,.68),"back":(233,89,-3,1.04),"chest":(235,214,85,.74)}


def illustration(spec):
    """Return a 480 × 340 inline SVG. Palette and seed are local to this draw."""
    figure = _Study(spec)
    forms = {"stalker":_stalker, "brute":_brute, "skitter":_skitter}
    weak_spots = forms[spec["body"]](figure)
    figure.sac(*weak_spots[spec["weak_point"]])
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 340" '
            'preserveAspectRatio="xMidYMid meet" stroke-linejoin="round" '
            f'fill="{figure.paint["ink"]}" role="img" aria-label="{spec["body"]} silhouette">'
            + "".join(figure.elements) + '</svg>')
