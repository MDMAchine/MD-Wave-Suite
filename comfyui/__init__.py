from .MD_Psychoacoustic_Scheduler import MD_Psychoacoustic_Scheduler
from .MD_Phase_Inversion_Guider import MD_Phase_Inversion_Guider

NODE_CLASS_MAPPINGS = {
    "MD_Psychoacoustic_Scheduler": MD_Psychoacoustic_Scheduler,
    "MD_Phase_Inversion_Guider": MD_Phase_Inversion_Guider,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MD_Psychoacoustic_Scheduler": "MD Psychoacoustic Scheduler v1.1",
    "MD_Phase_Inversion_Guider": "MD Phase Inversion Guider v1.1",
}
