"""Original non-musical effects for the Summit cards, mono 32 kHz.
Blade transients, damped metal modes and filtered air use a local deterministic
generator. Times are seconds from the corresponding visual impact.
"""
import zlib
import numpy as np

CUES = ('duel', 'pierce', 'crown', 'cleanse', 'alarm', 'blades', 'return',
        'counter', 'encore', 'repeat', 'relief', 'mirror', 'tour', 'finale', 'chain', 'snap')


def render(key, rate):
    rng = np.random.default_rng(zlib.crc32(('summit/' + key).encode()))
    out = np.zeros(int(1.1 * rate))

    def add(at, wave):
        i = int(rate * at)
        n = min(len(wave), len(out)-i)
        out[i:i+n] += wave[:n]

    def mode(at, hz, decay, volume, sweep=0, attack=.001):
        t = np.arange(int(rate*decay*5.6))/rate
        phase = 2*np.pi*(hz*t+sweep*.032*(1-np.exp(-t/.032)))
        add(at, volume*np.sin(phase)*np.exp(-t/decay)*(1-np.exp(-t/attack)))

    def air(at, duration, freq, level, rise=.33, tail=.22):
        size = int(rate*duration)
        u = np.arange(size)/size
        bins = np.fft.rfftfreq(size, 1/rate)
        noise = np.fft.rfft(rng.normal(size=size))
        band = np.exp(-np.log((bins+1)/freq)**2/(2*.60**2))
        wash = np.fft.irfft(noise*band, size)
        shape = np.exp(-((u-rise)/np.where(u<rise, max(.02,rise*.63),tail))**2)
        shape *= np.clip(u*65,0,1)*np.clip((1-u)*18,0,1)
        add(at, wash*shape*(level/max(.001,wash.std())))

    def impact(at, weight):
        mode(at, 76, .054, .49*weight, 186)
        mode(at, 129, .026, .21*weight, 242)
        air(at,.14,480,.17*weight,.045,.25)

    def steel(at, frequency, weight, sustain=.073):
        air(at,.07,4900,.108*weight,.036,.25)
        for scale, vol, decay in ((1,.28,1),(1.019,.13,.48),(1.76,.105,.66),(2.69,.053,.34),(4.05,.039,.26)):
            mode(at,frequency*scale,sustain*decay,vol*weight,frequency*.036*scale)

    def blade(at, weight, stretch, freq):
        air(at,.17*stretch,760,.19*weight,.42,.33)
        air(at+.022*stretch,.16*stretch,3380,.115*weight,.46,.31)
        mode(at+.018*stretch,420,.031*stretch,.109*weight,1640,.013)
        hit=at+.080*stretch
        impact(hit,.66*weight)
        steel(hit,freq,.8*weight,.054*stretch)

    if key=='duel':
        blade(0,1,.92,1410)
        air(.063,.14,1940,.08,.22)
    elif key=='pierce':
        blade(0,.91,.72,1804)
        mode(.057,1096,.084,.126,-610)
        steel(.087,2414,.38,.058)
    elif key=='crown':
        for i,hz in enumerate((1590,1267,1861,923)):
            blade(.135*i,.76 if i<3 else 1.25,.63 if i<3 else 1.08,hz)
        impact(.492,1.26)
        steel(.5,2115,.64,.116)
        air(.41,.43,1050,.113,.2,.44)
    elif key in ('cleanse','alarm'):
        bright=key=='cleanse'
        air(0,.31,3100 if bright else 1100,.097,.3,.34)
        steel(.044,1961 if bright else 796,.72,.11)
        steel(.098,2397 if bright else 1323,.45,.086)
        if not bright:impact(.077,.64)
    elif key in ('blades','return','counter','encore','repeat','relief'):
        count={'blades':3,'return':1,'counter':1,'encore':6,'repeat':5,'relief':3}[key]
        power=key in ('encore','repeat')
        gap=.035 if power else .022
        for i in range(count):
            at=i*gap
            depth=(i+1)/count
            hz=(1100+620*depth if key in ('blades','encore','relief') else 2230-1350*depth)
            air(at,.17,1150+1800*depth,.08,.46,.36)
            steel(at+.049,hz,.56 if power else .53,.052+.019*depth)
        contact=.05+(count-1)*gap
        impact(contact,1.26 if power else .64)
        if key=='return':mode(.014,1983,.066,.18,-1480,.026)
        if key=='counter':air(.012,.08,4950,.143,.16,.16)
        if key=='relief':air(.014,.38,2100,.16,.51,.38)
        if power:
            mode(.012,96 if key=='encore' else 57,.14,.29,390)
            air(contact,.39,614,.15,.14,.42)
            steel(contact,865 if key=='repeat' else 1512,.56,.12)
    elif key in ('chain','snap'):
        for i in range(6):
            at=.008+i*(.017 if key=='snap' else .035)
            steel(at,rng.uniform(1740,3220),rng.uniform(.34,.67),.023)
            mode(at,517+i*47,.023,.119,610)
        if key=='snap':
            impact(.085,1.29)
            steel(.11,1320,.83,.131)
            air(.085,.25,3660,.18,.05,.32)
        else:
            air(0,.3,1400,.107,.48,.35)
            mode(.04,360,.12,.086,740)
    else:
        phase={'mirror':.16,'tour':.10,'finale':.057}[key]
        air(0,phase+.22,1410,.135,.36,.42)
        air(.022,.31,3660,.076,.51,.42)
        for i in range(6):
            freq=620*1.27**i
            mode(.002+i*.006,freq,.12,.075,(.48 if key=='finale' else -.61)*freq,.036)
        impact(phase,.52 if key=='mirror' else .84)
        steel(phase,2090 if key=='mirror' else 1594,.41,.101)
        for shift in (.052,.094):
            delay=int(shift*rate)
            out[delay:]+=out[:-delay]*.19

    out -= out.mean()
    end=np.flatnonzero(abs(out)>max(abs(out))*.003)[-1]+1
    out=out[:min(len(out),end+int(.014*rate))]
    out[-160:]*=np.linspace(1,0,160)
    out=np.tanh(out*1.6)
    peak=.61 if key in ('finale','return','counter','mirror') else .81
    return np.rint(out*min(peak/np.max(abs(out)),.119/np.sqrt(np.mean(out*out)))*32767).astype('<i2')
