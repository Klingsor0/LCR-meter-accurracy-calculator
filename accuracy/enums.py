from enum import Enum

class Parameter(Enum):
    z_ph = "Z - PH"
    cs_d = "Cs - D"
    cp_d = "Cp - D"
    cs_q = "Cs - Q"
    cp_q = "Cp - Q"
    cs_rs = "Cs - Rs"
    cp_rp = "Cp - Rp"
    ls_d = "Ls - D"
    lp_d = "Lp - D"
    ls_q = "Ls - Q"
    lp_q = "Lp - Q"
    ls_rs = "Ls - Rs"
    lp_rp = "Lp - Rp"

class CableLength(Enum):
    ZERO  = "0 m"
    ONE   = "1 m"
    TWO   = "2 m"

class TemperatureRange(Enum):
    RANGE_1 = "0-8 C"
    RANGE_2 = "8-18 C"
    RANGE_3 = "18-28 C"
    RANGE_4 = "28-38 C"
    RANGE_5 = "38-48 C"
    RANGE_6 = "48-55 C"

class FrequencyRange(Enum):
    R1    = "< 1 kHz"
    R2    = "1 kHz – 100 kHz"
    R3    = "> 100 kHz"
    R4    = "> 100 kHz"

class OscillatorLevel(Enum):
    lt_one      = " < 1 Vrms"
    gt_one      = " > 1 Vrms"

class IntegrationTime(Enum):
    SHORT       = "Short"
    MED         = "Medium"
    LONG        = "Long"

class Model(Enum):
    original    = "Agilent 4285A"
    original1   = "Agilent 4285B"

class Region(Enum):
    A1          = "A1" 
    A2          = "A2" 
    A3          = "A3" 
    A4          = "A4" 
    A5          = "A5" 
    A6          = "A6" 
    A7          = "A7" 
    A8          = "A8" 
    UNDEFINED   = "U" 
