// R6 dorm AC controller - mechanical fit prototype, millimetres.
// Z=0 is the print bed in each individual part. Do not scale the STLs.
part = "assembled"; // [tray,face,coupon,assembled,exploded]
W=112; D=86; H=36; T=2.4; F=2.8; R=6;
frame_xy=[[-49,-35],[-49,35],[49,-35],[49,35]];
pcb_xy=[[-42,-25],[-42,25],[42,-25],[42,25]]; // assumed, do not transfer to R6 before placement review
module_xy=[-9,4]; // module board centre, proposed connector on +X
active_offset=[-4.0,0]; // provisional for actual touchscreen SKU, not measured
active_xy=module_xy+active_offset;
active_open=[51.0,38.5];
port_xy_in_y=-12; port_z=21; usb_open=[16,10];
ir_x=40; ir_y=[8,-4];
$fn=42;
eps=0.04;
assert(W<180 && D<180 && H+F<180);
module rr(w,d,r,z,h){translate([0,0,z])linear_extrude(height=h)
  offset(r=r) square([w-2*r,d-2*r],center=true);}
module rr_at(p,w,d,r,z,h){translate([p[0],p[1],0])rr(w,d,r,z,h);}
module pinh(p,r,z,h){translate([p[0],p[1],z])cylinder(r=r,h=h);}
module slot_x(y,z,w,h){translate([W/2-T-2,y,z])rotate([90,0,90])rr(w,h,min(h/2-0.01,2),0,T+5);}
module vents_north(){
  for(x=[-45,-40,-35,-30,-25]) 
    translate([x,D/2+1,26])rotate([90,0,0])rr(2.5,8,1.2,0,T+3);
}
module tray(){
difference(){
 union(){
  difference(){rr(W,D,R,0,H);rr(W-2*T,D-2*T,R-T,T,H);}
  for(p=frame_xy) hull(){pinh(p,4.3,T-eps,H-T+eps);
    pinh([sign(p[0])*(W/2-T-0.45),p[1]],1.05,T-eps,H-T+eps);}
  for(p=pcb_xy) pinh(p,3.9,T-eps,12.2);
  // Rounded low guides; battery is NOT squeezed or pierced. Use non-conductive removable restraint.
  for(y=[-29.5,29.5]) rr_at([0,y],68,2.7,1.3,T-eps,2.4);
 }
 for(p=frame_xy)pinh(p,1.27,H-8,8+eps);
 for(p=pcb_xy)pinh(p,1.55,5.7,10);
 slot_x(port_xy_in_y,port_z,usb_open[0],usb_open[1]);
 // opposite side: accessible temporary UART/service aperture, not a connector footprint
 translate([-W/2-1,12,21])rotate([90,0,90])rr(19,8,1.8,0,T+3);
 vents_north();
}
}
module face(){
 difference(){
 union(){
  rr(W,D,R,0,F);
  // Split locating tabs. No snaps; removable screws carry the shell.
  for(s=[-1,1])
    rr_at([0,s*(D/2-T-0.95)],29,1.3,0.6,F-eps,1.7);
  // Height stops outside active area. No clip pressing touch glass.
  for(y=[-1,1])
    rr_at([module_xy[0],module_xy[1]+y*22.55],68,1.8,0.7,F-eps,2.3);
 }
 rr_at(active_xy,active_open[0],active_open[1],1.6,-eps,F+2*eps);
 for(p=frame_xy){pinh(p,1.68,-eps,F+2*eps);pinh(p,2.9,-eps,0.85);}
 for(y=ir_y)pinh([ir_x,y],3.5,-eps,F+2*eps);
}
}
module coupon(){
 difference(){
   rr(84,48,2,0,2);
   rr_at(active_offset,active_open[0],active_open[1],1.6,-eps,2+2*eps);
 }
 // Fit guides test module width without assuming the four mounting holes.
 for(s=[-1,1]) rr_at([0,s*22.55],68,1.8,0.7,1.96,2.3);
}
if(part=="tray") tray();
if(part=="face") face();
if(part=="coupon") coupon();
if(part=="assembled" || part=="exploded"){
 color([.09,.10,.12]) tray();
 color([.20,.22,.25]) translate([0,0,H+F+(part=="exploded"?24:0)])rotate([180,0,0])face();
}
