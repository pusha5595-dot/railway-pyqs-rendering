"""Small SVG to BGRA/PNG/PDF bridge. Uses the system's Pango shaping via librsvg."""
import ctypes as C
from ctypes.util import find_library
P,I,D,S=C.c_void_p,C.c_int,C.c_double,C.c_char_p
ca,rs,go=[C.CDLL(find_library(n)) for n in ('cairo','rsvg-2','gobject-2.0')]
def api(lib,name,res,*params):
    f=getattr(lib,name); f.restype=res; f.argtypes=params
    return f
surf=api(ca,'cairo_image_surface_create',P,I,I,I)
ctx=api(ca,'cairo_create',P,P)
data=api(ca,'cairo_image_surface_get_data',P,P)
scale=api(ca,'cairo_scale',None,P,D,D)
destroy=api(ca,'cairo_destroy',None,P)
surface_free=api(ca,'cairo_surface_destroy',None,P)
flush=api(ca,'cairo_surface_flush',None,P)
png=api(ca,'cairo_surface_write_to_png',I,P,S)
read=api(rs,'rsvg_handle_new_from_data',P,S,C.c_size_t,P)
draw=api(rs,'rsvg_handle_render_cairo',I,P,P)
release=api(go,'g_object_unref',None,P)
pdf=api(ca,'cairo_pdf_surface_create',P,S,D,D)
page=api(ca,'cairo_show_page',None,P)
def paint(svg,c):
    b=svg.encode()
    h=read(b,len(b),None)
    if not h: raise ValueError('Invalid SVG')
    try:
        if not draw(h,c): raise RuntimeError('SVG render error')
    finally: release(h)
def raster(svg,width=1280,path=None):
    height=width*9//16
    s=surf(0,width,height); c=ctx(s)
    try:
        scale(c,width/1280,width/1280);paint(svg,c);flush(s)
        if path:
            if png(s,str(path).encode()): raise IOError(path)
        else: return C.string_at(data(s),width*height*4)
    finally: destroy(c); surface_free(s)
def pages(svgs,path,w,h):
    s=pdf(str(path).encode(),w,h);c=ctx(s)
    try:
        for svg in svgs:paint(svg,c);page(c)
    finally: destroy(c);surface_free(s)
