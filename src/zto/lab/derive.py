"""Where each equation of the optimizer cards comes from: a short derivation, step by step, and a picture to keep.

Written in the small notation of lineage.WHY (frac, sqrt, hat, _ and ^, sum). FROM maps every equation row of the cards
to one of these; rows that only say "as in Adam" have none.
"""

DERIVATIONS = {
    "grad_all": {
        "title": "Why the gradient points downhill",
        "steps": [
            ("L(w) = frac{1}{N} sum_{n=1}^{N} ℓ_n(w)", "The loss is the average error over all $N$ examples; $ℓ_n$ is the error on example $n$."),
            ("g_j = frac{∂L}{∂w_j}", "Entry $j$ of $g$ says how fast the loss rises when weight $j$ alone moves a little."),
            ("L(w + Δ) ≈ L(w) + g · Δ", "Close to $w$ the loss is almost flat like a tilted plane: a small step $Δ$ changes it by $g · Δ$ (first-order Taylor)."),
            ("g · Δ ≥ - |g| |Δ|", "Among steps of the same length $|Δ|$, $g · Δ$ is smallest when $Δ$ points exactly against $g$ (Cauchy–Schwarz). So $- g$ is the steepest way down."),
            ("", "Backpropagation gets every entry of $g$ at once: one pass forward through the network and one backward, per example."),
        ],
        "picture": "Blindfolded on a hillside: you feel which way the ground tilts under your feet, and that is all you know.",
    },
    "grad_batch": {
        "title": "Why a small batch is enough",
        "steps": [
            ("g_B = frac{1}{|B|} sum_{n ∈ B} ∇ℓ_n(w)", "The same average, over a random batch $B$ of examples instead of all $N$."),
            ("E[g_B] = ∇L_{all}(w)", "Every example is equally likely to be drawn, so on average the batch slope is the full slope: right on average, wrong in detail."),
            ("Var[g_B] ∝ frac{1}{|B|}", "Its noise falls with the batch: four times the batch halves the spread."),
            ("", "A step costs $|B|$ examples instead of $N$: with $N$ = 160 and $|B|$ = 16, ten noisy steps for the price of one exact step."),
        ],
        "picture": "An opinion poll instead of a census.",
    },
    "step": {
        "title": "Why step against the slope, and how far",
        "steps": [
            ("w <- w - η g", "With $D = g$ and $S = 1$ the common step is plain gradient descent."),
            ("L(w - η g) ≈ L(w) - η |g|^2", "Put $Δ = - η g$ into the tilted-plane picture: the loss falls by about $η |g|^2$, as long as the plane is a good guess."),
            ("L = frac{h}{2} w^2  ⇒  w <- w - η h w = (1 - η h) w", "In a valley of curvature $h$, each step multiplies the distance to the bottom by $1 - η h$."),
            ("|1 - η h| < 1  ⟺  η < frac{2}{h}", "It shrinks only while $η < 2/h$; beyond that every step overshoots further. That is the line in the edge-of-stability chart."),
        ],
        "picture": "Steps of a fixed fraction of the slope: long where the hill is steep, short near the bottom.",
    },
    "momentum": {
        "title": "Why a speed: old slopes added up",
        "steps": [
            ("m_t = g_t + β m_{t-1}", "Each step keeps $β$ of the old speed and adds the new slope."),
            ("m_t = g_t + β g_{t-1} + β^2 g_{t-2} + …", "Unrolled, the speed is a sum of all past slopes, older ones weighted less: with $β$ = 0.9 a slope from 10 steps ago still counts $0.9^{10}$ ≈ 0.35."),
            ("g + β g + β^2 g + … = frac{g}{1 - β}", "Where the slope keeps its direction the terms add up (a geometric series): with $β$ = 0.9, ten times as far."),
            ("g - β g + β^2 g - … = frac{g}{1 + β}", "Where it flips sign every step, as across a narrow valley, they cancel: about half a step."),
        ],
        "picture": "A heavy ball: it keeps rolling along the valley floor and does not bounce between the walls.",
    },
    "nesterov": {
        "title": "Why look one step ahead",
        "steps": [
            ("m_{t+1} = β m_t + g_{t+1}", "Next step's speed will be the speed now, kept by $β$, plus a slope that is not known yet."),
            ("g_{t+1} ≈ g_t  ⇒  m_{t+1} ≈ β m_t + g_t", "Guess that slope with today's."),
            ("D = g_t + β m_t", "Step with that guess now: the speed you are about to have. When the slope turns, the guess turns first, so the ball brakes a step earlier (Nesterov 1983, in the form of Sutskever et al. 2013)."),
        ],
        "picture": "A cyclist who starts braking before the bend, not in it.",
    },
    "adagrad": {
        "title": "Why divide by the root of the squared slopes",
        "steps": [
            ("s_t = sum_{i=1}^{t} g_i^2", "Each weight keeps its own sum of squared slopes."),
            ("sqrt{s_t} = sqrt{t} · sqrt{frac{1}{t} sum_{i=1}^{t} g_i^2}", "Its root is $sqrt{t}$ times the typical size (the root mean square) of that weight's slopes."),
            ("frac{g_t}{sqrt{s_t}} ≈ frac{1}{sqrt{t}} · frac{g_t}{rms(g)}", "So every weight steps in its own units: one with big slopes and one with tiny slopes both move about $η / sqrt{t}$."),
            ("", "The $1 / sqrt{t}$ is the price: the sum only grows, so steps keep shrinking even when a weight still has far to go. RMSprop fixes that."),
        ],
        "picture": "Each weight has its own odometer, and the further it has come, the more carefully it steps.",
    },
    "rmsprop": {
        "title": "Why a fading average of squared slopes",
        "steps": [
            ("s_t = (1 - β) sum_{k=0}^{t-1} β^k g_{t-k}^2", "Unrolled: the latest slopes count most, and the weights $(1 - β) β^k$ add up to $1 - β^t$, almost 1."),
            ("frac{1}{1 - β} = 10", "With $β$ = 0.9 it remembers about the last 10 steps, so a weight that was busy long ago is not slowed down for ever."),
            ("frac{c g}{sqrt{c^2 s}} = frac{g}{sqrt{s}}", "Multiply the loss by any $c$ and the step stays the same: the rate no longer depends on how big the slopes happen to be."),
        ],
        "picture": "A gauge of recent mileage instead of an odometer.",
    },
    "adam_m": {
        "title": "Why Adam averages the slopes instead of adding them",
        "steps": [
            ("m_t = (1 - β_1) sum_{k=0}^{t-1} β_1^k g_{t-k}", "The same speed as Momentum, but each slope enters with weight $1 - β_1$."),
            ("(1 - β_1) sum_{k=0}^{∞} β_1^k = 1", "The weights add up to 1, so $m$ is an average slope, not ten times one: the rate means the same with or without the memory."),
        ],
        "picture": "The heavy ball again, with its speed measured in slopes.",
    },
    "adam_s": {
        "title": "RMSprop's memory, with a longer reach",
        "steps": [
            ("s_t = (1 - β_2) sum_{k=0}^{t-1} β_2^k g_{t-k}^2", "The fading average of squared slopes, as in RMSprop."),
            ("frac{1}{1 - β_2} = 1000", "With $β_2$ = 0.999 it reaches back about 1,000 steps: a steadier estimate of each weight's slope size than the speed $m$, which reaches back 10."),
        ],
        "picture": "A slow gauge for how loud each weight is, beside a quick one for which way it goes.",
    },
    "bias": {
        "title": "Why divide by $1 - β^t$",
        "steps": [
            ("m_0 = 0", "Both averages start at zero."),
            ("m_t = (1 - β_1) sum_{k=0}^{t-1} β_1^k g_{t-k}", "After $t$ steps only $t$ slopes have come in."),
            ("g_i = g  ⇒  m_t = (1 - β_1) frac{1 - β_1^t}{1 - β_1} g = (1 - β_1^t) g", "If every slope were the same $g$, the finite geometric sum gives $(1 - β_1^t) g$: too small by exactly that factor."),
            ("hat{m}_t = frac{m_t}{1 - β_1^t} = g", "Dividing undoes it. At $t$ = 1: $m_1$ = 0.1 g, but $hat{m}_1$ = g."),
            ("t = 1:  frac{m_1}{sqrt{s_1}} = frac{0.1 g}{sqrt{0.001} |g|} ≈ ±3.2", "Without the correction the first step would be three times too long, because $s$ (with $β_2$ = 0.999) starts even further below its true value than $m$. Corrected, $hat{m}_1 / sqrt{hat{s}_1}$ = ±1."),
        ],
        "picture": "A new thermometer that starts at zero: read it with a correction until it has warmed up.",
    },
    "nadam": {
        "title": "Nesterov's look-ahead, inside Adam",
        "steps": [
            ("m_{t+1} = β_1 m_t + (1 - β_1) g_{t+1}", "Next step's average, which needs a slope not known yet."),
            ("g_{t+1} ≈ g_t", "Guess it with today's slope, as in Nesterov."),
            ("D = β_1 frac{m_t}{1 - β_1^{t+1}} + (1 - β_1) frac{g_t}{1 - β_1^t}", "Then correct each part for starting at zero, with the step count it belongs to (Dozat 2016)."),
        ],
        "picture": "Adam's cyclist, braking before the bend.",
    },
    "l2": {
        "title": "Weight decay through the loss",
        "steps": [
            ("L' = L + frac{λ}{2} |w|^2  ⇒  ∇L' = g + λ w", "A penalty on large weights in the loss adds $λ w$ to the slope."),
            ("frac{g + λ w}{S}", "In Adam that slope is then divided by $S$: weights with a loud history are pulled back less than quiet ones. The decay is uneven."),
        ],
        "picture": "Rubber bands of different strengths, the weakest on the busiest weights.",
    },
    "decoupled": {
        "title": "Why decay the weights outside the slope",
        "steps": [
            ("w <- w - η frac{D}{S} - η λ w", "The decay no longer passes through $S$."),
            ("w <- (1 - η λ) w - η frac{D}{S}", "Rearranged: every weight first shrinks by the same factor $1 - η λ$, then takes its step (Loshchilov and Hutter 2019)."),
            ("η = 0.1,  λ = 0.1  ⇒  1 - η λ = 0.99", "With the lab's settings each weight loses 1% per step unless the data keep pushing it, whatever its history."),
        ],
        "picture": "One rubber band of the same strength on every weight.",
    },
    "shampoo_sums": {
        "title": "Adagrad for a whole layer",
        "steps": [
            ("G ∈ R^{r × c}", "One layer's slopes as a matrix: $r$ neurons, $c$ inputs each."),
            ("L = sum_t G_t G_t^T,   R = sum_t G_t^T G_t", "Adagrad keeps a sum of squares per weight. Shampoo keeps two small matrices: $L$ ($r × r$) sums how the rows' slopes move together, $R$ ($c × c$) the columns'."),
            ("(r c)^2  →  r^2 + c^2", "The full version, which tracks every pair of weights, would need $(r c)^2$ numbers; two small matrices are affordable (Gupta et al. 2018)."),
        ],
        "picture": "Instead of a ledger for every pair of weights, one for the rows and one for the columns.",
    },
    "shampoo_root": {
        "title": "Why the power is $-1/4$",
        "steps": [
            ("C ≈ L^{1/2} ⊗ R^{1/2}", "Full-matrix Adagrad divides the flattened layer by $C^{1/2}$, the root of how all its slopes move together. Shampoo stands in a product of its two small matrices for $C$."),
            ("(L^{1/2} ⊗ R^{1/2})^{-1/2} = L^{-1/4} ⊗ R^{-1/4}", "Each factor gets half of the $-1/2$: a fourth root on each side."),
            ("(A ⊗ B) vec(G) = vec(A G B^T)", "A Kronecker product acting on the layer flattened row by row is just a matrix on each side, so the step is $L^{-1/4} G R^{-1/4}$ ($R$ is symmetric)."),
            ("G = U Σ V^T  ⇒  L^{-1/4} G R^{-1/4} = U Σ^{-1/2} Σ Σ^{-1/2} V^T = U V^T", "With one step's sums, $L = G G^T = U Σ^2 U^T$ and $R = G^T G = V Σ^2 V^T$, so the two fourth roots cancel the stretch $Σ$: exactly Muon's update."),
        ],
        "picture": "Squeezing a stretched layer back into a ball, from both sides at once.",
    },
    "lion": {
        "title": "Why only the sign",
        "steps": [
            ("u = β_1 m + (1 - β_1) g", "A mix of the remembered speed and the fresh slope."),
            ("sign(u_j) ∈ {-1, +1}", "Each weight keeps only the direction, so every weight steps exactly $η$, however loud or quiet its slope."),
            ("frac{hat{m}}{sqrt{hat{s}}} ≈ sign(g)", "Adam's step is close to this anyway where a slope keeps its direction. Lion was found by a computer search over update rules (Chen et al. 2023) and keeps one memory instead of two."),
            ("β_1 = 0.9 < β_2 = 0.99", "The step uses a fresher mix than the memory keeps: it reacts quickly while the memory stays smooth."),
            ("", "Because every step is as long as it can be, Lion's rate is set several times lower than AdamW's, and its weight decay higher."),
        ],
        "picture": "A walker who only asks left or right, and always takes the same stride.",
    },
    "sf_point": {
        "title": "Where Schedule-Free measures the slope",
        "steps": [
            ("y = (1 - β_1) z + β_1 w", "Two sequences: $z$ takes the steps, $w$ is their average. The slope is measured at $y$, between them and close to the smooth $w$ ($β_1$ = 0.9)."),
            ("", "Measuring between the fast point and the smooth one acts like momentum, without a separate speed (Defazio et al. 2024)."),
        ],
        "picture": "A dog on a lead: it runs ahead, and you feel the ground where the two of you meet.",
    },
    "sf_average": {
        "title": "Why the average replaces a falling rate",
        "steps": [
            ("z <- z - η frac{D}{S}", "The steps themselves keep a constant rate."),
            ("w_t = (1 - frac{1}{t+1}) w_{t-1} + frac{1}{t+1} z_t", "The weights you get are updated with $c = 1 / (t + 1)$."),
            ("w_t = frac{1}{t+1} sum_{i=0}^{t} z_i", "That is the plain average of every point so far: if $w_{t-1}$ is the average of $t$ points, $frac{t}{t+1} w_{t-1} + frac{1}{t+1} z_t$ is the average of $t + 1$."),
            ("", "Averaging cancels the zig-zag of the steps, as a falling rate would (Polyak averaging), so there is no schedule to choose."),
        ],
        "picture": "Many shaky photos of the same spot, laid on top of each other until it is sharp.",
    },
    "muon_ortho": {
        "title": "Why $U V^T$: every direction equally far",
        "steps": [
            ("D = U Σ V^T", "Any matrix is a rotation, a stretch by its singular values $Σ$, and another rotation (the singular value decomposition)."),
            ("D D^T = U Σ V^T V Σ U^T = U Σ^2 U^T", "$V^T V$ = I, so the inner rotations cancel."),
            ("(D D^T)^{-1/2} = U Σ^{-1} U^T", "The inverse square root acts on the stretch only."),
            ("(D D^T)^{-1/2} D = U Σ^{-1} U^T U Σ V^T = U V^T", "Every singular value becomes 1: the layer moves equally far in every direction its slope points to, quiet directions as far as loud ones."),
            ("X <- a X + b (X X^T) X + c (X X^T)^2 X", "An SVD is slow, so Muon repeats this five times on $D$ divided by its size; on each singular value it is the polynomial $a σ + b σ^3 + c σ^5$, which pushes every $σ$ between 0 and 1 to about 0.7 to 1.2 (Jordan et al. 2024)."),
        ],
        "picture": "An equalizer with every band set to the same volume.",
    },
    "muon_scale": {
        "title": "Why $0.2 sqrt{max(r, c)}$",
        "steps": [
            ("|U V^T|_F^2 = min(r, c)", "$U V^T$ has $min(r, c)$ singular values, all 1, so its squared entries add up to $min(r, c)$."),
            ("rms(U V^T) = sqrt{frac{min(r, c)}{r c}} = frac{1}{sqrt{max(r, c)}}", "Spread over $r c$ entries, a typical entry is $1 / sqrt{max(r, c)}$: smaller in bigger layers."),
            ("0.2 sqrt{max(r, c)} · rms(U V^T) = 0.2", "The factor makes every layer's step about 0.2 per weight, the size of a typical AdamW step, so AdamW's rate and weight decay carry over (PyTorch's Muon calls this match_rms_adamw)."),
        ],
        "picture": "Turning every layer's volume knob to the same loudness.",
    },
    "noise_gate": {
        "title": "Where the gate comes from",
        "steps": [
            ("D D^T + τ^2 I = U (Σ^2 + τ^2) U^T", "Adding $τ^2 I$ raises every squared singular value by $τ^2$."),
            ("(D D^T + τ^2 I)^{-1/2} D = U frac{Σ}{sqrt{Σ^2 + τ^2}} V^T", "The same steps as for Muon, with $Σ^2 + τ^2$ in place of $Σ^2$."),
            ("frac{σ}{sqrt{σ^2 + τ^2}} ≈ 1  for  σ ≫ τ,   ≈ frac{σ}{τ}  for  σ ≪ τ", "Directions much louder than the noise level $τ$ are set to 1, as in Muon; directions below it stay small, as in SGD, instead of being turned up."),
            ("", "$τ$ comes from the difference between the slopes of the two halves of each batch: what the halves disagree on is noise."),
        ],
        "picture": "A noise gate on a microphone: loud voices pass at full volume, hiss stays quiet.",
    },
}

# every equation row of the cards, as written in lineage.WHY without its [[marks]], to the derivation it needs
FROM = {
    "g = ∇L_{all}(w)": "grad_all",
    "D = g": "step",
    "S = 1": "step",
    "g = ∇L_{B}(w)": "grad_batch",
    "D = g,   S = 1": "step",
    "m <- β m + g": "momentum",
    "D = m": "momentum",
    "D = g + β m": "nesterov",
    "s <- s + g^2": "adagrad",
    "S = sqrt{s} + ε": "adagrad",
    "s <- β s + (1 - β) g^2": "rmsprop",
    "D = g,   S = sqrt{s} + ε": "adagrad",
    "m <- β_1 m + (1 - β_1) g": "adam_m",
    "s <- β_2 s + (1 - β_2) g^2": "adam_s",
    "D = frac{m}{1 - β_1^t} = hat{m}": "bias",
    "S = sqrt{frac{s}{1 - β_2^t}} + ε": "bias",
    "m, s, S": None,
    "D = frac{m}{1 - β_1^t}": "bias",
    "D = β_1 frac{m}{1 - β_1^{t+1}} + (1 - β_1) frac{g}{1 - β_1^t}": "nadam",
    "D, S": None,
    "g <- g + λ w": "l2",
    "w <- w - η frac{D}{S} - η λ w": "decoupled",
    "L <- L + G G^T,   R <- R + G^T G": "shampoo_sums",
    "S = sqrt{s},  s = sum of g^2": "adagrad",
    "frac{D}{S} = L^{-1/4} G R^{-1/4}": "shampoo_root",
    "u = β_1 m + (1 - β_1) g": "lion",
    "m <- β_2 m + (1 - β_2) g": "lion",
    "D = frac{m}{1 - β_1^t},   S = sqrt{frac{s}{1 - β_2^t}} + ε": "bias",
    "D = sign(u),   S = 1": "lion",
    "y = (1 - β_1) z + β_1 w": "sf_point",
    "g = ∇L_B(y),   D = g,   S = sqrt{hat{s}} + ε": "sf_point",
    "z <- z - η frac{D}{S}": "sf_average",
    "w <- (1 - c) w + c z,   c = frac{1}{t + 1}": "sf_average",
    "M <- β M + G": "momentum",
    "D = G + β M": "nesterov",
    "S = sqrt{s},  per weight": "rmsprop",
    "frac{D}{S} = (D D^T)^{-1/2} D = U V^T": "muon_ortho",
    "w <- w - η · 0.2 sqrt{max(r, c)} · U V^T": "muon_scale",
    "M <- β M + G,   D = G + β M": "nesterov",
    "frac{D}{S} = (D D^T)^{-1/2} D": "muon_ortho",
    "frac{D}{S} = (D D^T + τ^2 I)^{-1/2} D = U frac{Σ}{sqrt{Σ^2 + τ^2}} V^T": "noise_gate",
}


def key_of(row_source):
    """The derivation for one equation row of lineage.WHY, or None."""
    return FROM[row_source.replace("[[", "").replace("]]", "")]


# for each derivation: the symbols it stars, a line to remember, a question to check yourself (retrieval practice),
# and an interactive picture shown under one of its steps (viz: name, step index)
EXTRA = {
    "grad_all": {"cast": ["L", "w", "g", "Δ"], "hook": "The gradient is the uphill arrow; we walk against it.", "viz": ("tangent", 3),
                 "quiz": ("You take one step of fixed length. To first order, which way lowers the loss the most?", ["Against $g$", "Along $g$", "At right angles to $g$"], 0, "$g · Δ$ is most negative when $Δ$ points against $g$.")},
    "grad_batch": {"cast": ["g", "B", "N"], "hook": "A poll, not a census: its noise shrinks with the root of the batch.", "viz": ("batch", 2),
                   "quiz": ("The batch grows from 16 to 64 examples. The spread of the slope's noise…", ["halves", "falls to a quarter", "stays the same"], 0, "The spread falls like $1 / sqrt{|B|}$: four times the batch, half the spread.")},
    "step": {"cast": ["w", "g", "η", "h"], "hook": "Too long a step jumps over the valley: keep η below 2/h.", "viz": ("valley", 3),
             "quiz": ("A valley has curvature $h$ = 4. Which rate still gets to the bottom?", ["$η$ = 0.4", "$η$ = 0.6", "$η$ = 1"], 0, "It needs $η < 2 / h$ = 0.5; at 0.6 every step overshoots further.")},
    "momentum": {"cast": ["m", "g", "β"], "hook": "Speed is a memory of direction.", "viz": ("geometric", 2),
                 "quiz": ("With $β$ = 0.9, a slope that keeps the same direction moves the weights about how far, compared with plain SGD?", ["10 times as far", "0.9 times as far", "Twice as far"], 0, "$1 / (1 - β)$ = 10: the past slopes add up.")},
    "nesterov": {"cast": ["m", "g", "β", "D"], "hook": "Brake before the bend.", "viz": ("lookahead", 2),
                 "quiz": ("What does Nesterov use that plain momentum does not?", ["A guess of next step's speed", "The slope on all examples", "A separate rate for every weight"], 0, "$D = g + β m$ is next step's speed, guessed with today's slope.")},
    "adagrad": {"cast": ["s", "g", "t"], "hook": "Every weight its own odometer, and it never resets.", "viz": ("odometer", 3),
                "quiz": ("Why do Adagrad's steps keep shrinking?", ["Its sum of squared slopes only grows", "A schedule lowers the rate", "The speed fades"], 0, "$sqrt{s_t}$ grows like $sqrt{t}$, so the step falls like $1 / sqrt{t}$.")},
    "rmsprop": {"cast": ["s", "g", "β"], "hook": "Adagrad that forgets.", "viz": ("geometric:avg:0.9", 1),
                "quiz": ("Multiply the loss by 100. RMSprop's step…", ["stays the same", "grows 100 times", "grows 10 times"], 0, "$g$ grows 100 times and so does $sqrt{s}$: they cancel.")},
    "adam_m": {"cast": ["m", "g", "β"], "hook": "Average, don't add.", "viz": ("geometric:avg:0.9", 1),
               "quiz": ("With $β_1$ = 0.9 and the same slope $g$ every step, Adam's $m$ tends to…", ["$g$", "10 g", "0.1 g"], 0, "The weights $(1 - β_1) β_1^k$ add up to 1: an average.")},
    "adam_s": {"cast": ["s", "g", "β"], "hook": "A slow gauge for how loud each weight is.", "viz": ("geometric:avg:0.999", 1),
               "quiz": ("Roughly how many recent steps does $β_2$ = 0.999 remember?", ["1,000", "10", "100,000"], 0, "$1 / (1 - β_2)$ = 1,000.")},
    "bias": {"cast": ["m", "s", "β", "t"], "hook": "Divide out the zeros you started from.", "viz": ("bias", 4),
             "quiz": ("After the first step, $m$ = 0.1 g. What is $hat{m}$?", ["$g$", "0.1 g", "10 g"], 0, "$hat{m}_1 = m_1 / (1 - 0.9)$ = g.")},
    "nadam": {"cast": ["m", "g", "β", "t"], "hook": "Adam, braking before the bend.", "viz": ("lookahead", 2),
              "quiz": ("NAdam is…", ["Adam with Nesterov's look-ahead", "Adam with weight decay", "Adam without the bias correction"], 0, "It guesses next step's average with today's slope.")},
    "l2": {"cast": ["w", "g", "λ", "S"], "hook": "A penalty inside the loss gets divided like everything else.", "viz": ("decay", 1),
           "quiz": ("With weight decay added to the slope in Adam, which weights are pulled back least?", ["Those with loud slopes", "Those with quiet slopes", "All equally"], 0, "Their large $S$ divides the pull $λ w$.")},
    "decoupled": {"cast": ["w", "η", "λ", "D", "S"], "hook": "Shrink first, then step.", "viz": ("decay", 1),
                  "quiz": ("$η$ = 0.1 and $λ$ = 0.1. With no slope at all, one step leaves a weight at…", ["0.99 of itself", "0.9 of itself", "the same value"], 0, "$1 - η λ$ = 0.99.")},
    "shampoo_sums": {"cast": ["G", "L", "R"], "hook": "Two small ledgers instead of one huge one.", "viz": ("kronecker", 2),
                     "quiz": ("Why two small matrices instead of one big one?", ["One for every pair of weights would need $(r c)^2$ numbers", "Two give the exact full-matrix answer", "Adagrad needs two"], 0, "For a 100 × 100 layer that is 10⁸ numbers against 2 × 10⁴.")},
    "shampoo_root": {"cast": ["G", "L", "R", "U", "Σ", "V"], "hook": "Two quarter-roots make one half-root.", "viz": ("singular:shampoo", 3),
                     "quiz": ("With a single step's sums, Shampoo's update equals…", ["$U V^T$, Muon's update", "$G$ itself", "the sign of $G$"], 0, "The fourth roots of $G G^T$ and $G^T G$ cancel the stretch $Σ$.")},
    "lion": {"cast": ["m", "g", "u", "β"], "hook": "Only left or right, and always the same stride.", "viz": ("sign", 1),
             "quiz": ("Weight A has slope 0.001, weight B has slope 5, both positive. With Lion, which steps further?", ["Both equally far", "B", "A"], 0, "$sign(u)$ is +1 for both: every step is exactly $η$.")},
    "sf_point": {"cast": ["y", "z", "w", "β"], "hook": "Measure the slope between the runner and its average.", "viz": ("average", 0),
                 "quiz": ("Where does Schedule-Free measure the slope?", ["At $y$, between $z$ and its average $w$", "At $z$", "At $w$"], 0, "$y = (1 - β_1) z + β_1 w$.")},
    "sf_average": {"cast": ["z", "w", "c", "t"], "hook": "Average the path instead of slowing down.", "viz": ("average", 3),
                   "quiz": ("With $c = 1 / (t + 1)$, the weights $w$ are…", ["the plain average of every point so far", "the last point", "an average that forgets old points"], 0, "By induction, $w_t$ is the average of $z_0$ … $z_t$.")},
    "muon_ortho": {"cast": ["D", "U", "Σ", "V", "σ"], "hook": "Every direction the same length.", "viz": ("singular", 4),
                   "quiz": ("Muon's update $U V^T$ has singular values…", ["all equal to 1", "equal to those of $D$", "all equal to 0.2"], 0, "$(D D^T)^{-1/2}$ divides each $σ$ by itself.")},
    "muon_scale": {"cast": ["U", "V", "r", "c"], "hook": "Same loudness as AdamW.", "viz": ("rmsbars", 2),
                   "quiz": ("Why multiply by $0.2 sqrt{max(r, c)}$?", ["So a layer's step is about as big as a typical AdamW step", "To add noise", "To undo the orthogonalization"], 0, "It makes the typical entry 0.2, whatever the layer's shape.")},
    "noise_gate": {"cast": ["D", "Σ", "σ", "τ"], "hook": "Loud passes, hiss stays quiet.", "viz": ("gate", 2),
                   "quiz": ("A direction with $σ$ far below the noise level $τ$ ends up…", ["small, about $σ / τ$", "set to 1, as in Muon", "exactly 0"], 0, "$σ / sqrt{σ^2 + τ^2}$ ≈ $σ / τ$ when $σ ≪ τ$.")},
}

# what each symbol is, for the cards that open when you point at one. Some letters mean something else in one
# derivation (L and R in Shampoo, c in Schedule-Free): CAST_MEANING has those.
SYMBOLS = {
    "x": ("position", "Where the search is: one candidate solution, a point on the map.", "x", "one number per direction"),
    "f": ("cost", "How bad a solution is; the height of the landscape. Lower is better.", "world.cost(x)", "one number"),
    "w": ("weights", "The numbers the network learns. Training changes them, a small step at a time.", "w", "one number per weight: 33 to 337 here"),
    "g": ("slope (gradient)", "For every weight: if it grows a little, how fast does the loss rise? Negative means growing it helps.", "g", "one number per weight"),
    "L": ("loss", "How wrong the network is on the examples, as one number. Lower is better: the height of the hill.", "world.cost(w)", "one number"),
    "η": ("learning rate", "How far one step goes. The one setting that matters most.", "rate", "one number, e.g. 0.1"),
    "B": ("batch", "The few examples a slope is measured on, drawn at random for every step.", "batch", "16 examples here"),
    "N": ("number of examples", "All the training points.", "len(world.examples)", "160 for the spiral"),
    "m": ("speed (momentum)", "A running sum or average of past slopes: where the steps have been going lately.", "m", "one number per weight"),
    "M": ("speed of a layer", "The speed, arranged as a matrix like the layer's weights.", "m", "one matrix per layer"),
    "s": ("size memory", "A running record of each weight's squared slopes: how loud that weight usually is.", "s", "one number per weight"),
    "D": ("direction", "Which way each weight steps, before the division by S.", "d", "one number per weight"),
    "S": ("scale", "What each weight's step is divided by: big S, short step.", "S", "one number per weight"),
    "β": ("how much is kept", "Between 0 and 1: the share of the old memory kept at every step. 0.9 keeps 90%.", "beta, b1, b2", "one number"),
    "t": ("step count", "How many steps have been taken so far.", "t", "1, 2, 3, …"),
    "ε": ("a tiny number", "Added so that nothing is ever divided by zero.", "1e-8", "10⁻⁸"),
    "λ": ("weight decay", "How strongly every weight is pulled back towards zero.", "decay", "one number, e.g. 0.1"),
    "∇": ("all slopes of", "∇L is the slope of L for every weight at once: the gradient.", "world.slope(w, ...)", "an operation"),
    "ℓ": ("loss on one example", "How wrong the network is on a single training point.", "", "one number"),
    "Δ": ("a small step", "A change to all the weights at once.", "", "one number per weight"),
    "h": ("curvature", "How fast the slope itself changes: a narrow valley has a large h.", "", "one number"),
    "G": ("a layer's slopes", "The slopes of one layer arranged like its weights: one row per neuron, one column per input.", "layer", "r × c"),
    "U": ("output rotation", "From the singular value decomposition: directions on the output side. It turns, never stretches.", "", "r × r"),
    "V": ("input rotation", "From the singular value decomposition: directions on the input side. It turns, never stretches.", "", "c × c"),
    "Σ": ("stretches", "The singular values: how strongly the matrix stretches each of its directions.", "", "a diagonal of min(r, c) numbers"),
    "σ": ("one stretch", "One singular value: the length of one direction of the matrix.", "", "one number"),
    "τ": ("noise level", "How big the slopes' noise is, measured from the two halves of each batch.", "noise", "one number per layer"),
    "u": ("the mix", "A mix of the speed and the fresh slope, before taking its sign.", "u", "one number per weight"),
    "y": ("measuring point", "Where Schedule-Free measures the slope: between z and its average w.", "y", "one number per weight"),
    "z": ("where the steps go", "The fast, noisy sequence that takes the steps.", "z", "one number per weight"),
    "r": ("rows", "The number of neurons in the layer.", "len(layer)", "a count"),
    "I": ("identity", "The matrix that changes nothing: ones on the diagonal.", "", "square"),
    "E": ("expected value", "The average over every batch that could have been drawn.", "", "an operation"),
}
CAST_MEANING = {
    ("shampoo_sums", "L"): ("left sum", "Shampoo's sum of G Gᵀ: how the rows' slopes move together.", "", "r × r"),
    ("shampoo_sums", "R"): ("right sum", "Shampoo's sum of Gᵀ G: how the columns' slopes move together.", "", "c × c"),
    ("shampoo_root", "L"): ("left sum", "Shampoo's sum of G Gᵀ: how the rows' slopes move together.", "", "r × r"),
    ("shampoo_root", "R"): ("right sum", "Shampoo's sum of Gᵀ G: how the columns' slopes move together.", "", "c × c"),
    ("sf_average", "c"): ("averaging weight", "How much the newest point counts in the average: 1/(t + 1).", "c", "one number"),
    ("muon_scale", "c"): ("columns", "The number of inputs of each neuron in the layer.", "len(layer[0])", "a count"),
}

# the comparison table in words: what D and S say, and what changed against the parent
WORDS = {
    "gd": ("straight down the exact slope", "the same for every weight", "The start: measure the slope on every example, step against it."),
    "sgd": ("straight down the slope", "the same for every weight", "Measure the slope on 16 random examples instead of all of them."),
    "momentum": ("along the remembered speed, a sum of past slopes", "the same for every weight", "Step along the speed instead of the slope now: steady directions add up, zig-zags cancel."),
    "nesterov": ("the slope plus where the speed goes next", "the same for every weight", "Add next step's speed in advance, so it brakes before the bend."),
    "adagrad": ("straight down the slope", "the root of all its past squared slopes, per weight", "Divide each weight's step by its own history: loud weights step short, quiet ones long."),
    "rmsprop": ("straight down the slope", "the root of its recent squared slopes, per weight", "Let the history fade, so the steps stop shrinking."),
    "adam": ("the average slope, corrected for starting at zero", "the root of recent squared slopes, corrected", "Momentum's direction divided by RMSprop's scale, both corrected for the zero start."),
    "nadam": ("the average slope, one step ahead", "the root of recent squared slopes, corrected", "Look one step ahead, as Nesterov does, inside Adam."),
    "adamw": ("the average slope, corrected", "the root of recent squared slopes, corrected", "Shrink every weight by the same share, outside the slope."),
    "shampoo": ("the whole layer's slopes", "the roots of the layer's row and column history", "Divide whole layers, not single weights."),
    "lion": ("only the sign: +1 or −1", "the same for every weight", "Keep only which way: every weight steps exactly as far."),
    "schedule_free": ("the slope, measured between the steps and their average", "the root of recent squared slopes", "Average the path instead of lowering the rate."),
    "muon": ("the layer's speed, one step ahead", "the layer's own size in every direction", "Make every direction of a layer the same length."),
    "noise_muon": ("the layer's speed, one step ahead", "as Muon, but directions below the noise stay small", "Do not turn up directions that are only noise."),
}
