// 浴室蓝牙音响外壳 v1  —— 半圆柱 + 背板挂耳
// 坐标: x=宽度, y=深度(0=贴墙背面, +y=朝外), z=高度
// 导出: openscad -D 'part="front"' -o front_shell.stl speaker.scad
//       openscad -D 'part="back"'  -o back_plate.stl  speaker.scad
part = "assembly";   // "front" | "back" | "assembly"

$fn = 96;
R   = 40;     // 外半径 (直径80)
H   = 120;    // 高度
t   = 2;      // 壁厚
// ---- 密封框 ----
fw  = 8;      // 开口一圈加厚框宽度
fy  = 5;      // 加厚框深度
gi  = 3.5;    // 密封槽中心线距外边
gw  = 3.0;    // 槽宽 (配 2x2mm 方形硅胶条, 填充率约 83%)
gd  = 1.6;    // 槽深 (压缩 20%)
// ---- 螺丝 (M3 热熔铜螺母 + M3 沉头螺丝) ----
ins_d = 4.0;  ins_h = 6;
boss_d = 8;   boss_h = 10;
bx = R - 7.5;
boss_pos = [[-bx,7.5],[bx,7.5],[-bx,60],[bx,60],[-bx,H-7.5],[bx,H-7.5]];
// ---- 喇叭 (Ø40 防水喇叭) ----
// ---- 喇叭 (方盒形防水喇叭 27.9x30.7x15, 两侧安装耳) ----
spk_z  = 95;            // 喇叭中心高度
spk_w  = 27.9; spk_h = 30.7; spk_dep = 15;   // 本体 宽(x) x 高(z) x 深(y)
spk_front = 6.1;        // 安装耳平面到喇叭正面的距离 (实测约 6~6.2)
ear_t  = 2.1;           // 安装耳厚度
ear_cc = 37;            // 两耳孔中心距 (实测)
ear_span = 44.1; ear_h = 13.5;
spk_clr = 0.25;         // 本体与挡板开口单边间隙
wire_w = 7; wire_d = 5; // v2.4.2 喇叭过线缺口: 开在方孔上边正中, 宽 x 深(向上). 实物引线从本体一条长边中间、离正面约 4mm 处引出(根部约 4x3 + 一圈胶), 装配时线朝上, 缺口与喇叭四周一起用硅酮胶填满
grille_r = 16;          // 网孔区域半径 (出声孔约 Ø27)
Yb     = 25;  // 挡板后表面(喇叭安装耳贴合面)位置; 挡板占 y=Yb..Yb+2
drain_z = 73.2; // 排水孔中心高度 (孔径 2.4)
led_y0 = 26;  // 导光柱套管起点
// ---- 背板 ----
bp_t   = 3;
tab_r  = 20;  hook_d = 8;
// ---- PCB 54x26, 4 个 M2 自攻柱 ----
pcb_w = 54; pcb_h = 26; pcb_z0 = 10; so_h = 5;
pcb_holes = [[-24,pcb_z0+3],[24,pcb_z0+3],[-24,pcb_z0+pcb_h-3],[24,pcb_z0+pcb_h-3]];
// ---- 电池 103450 (10x34x52) ----
bat_z0 = 38; bat_h = 34; bat_w = 52;   // 实物 10x34x52
// ---- 底部开孔 ----
btn_pos  = [-14, 22];  btn_d = 12.4;      // M12x0.75 防水自锁按钮: 头 Ø14.5 高 1.8, 螺母对边 14 / 对角 16, 壳内长约 23 + 尾部插座约 15
pogo_pos = [ 14, 22];  pogo_w = 13.0; pogo_l = 4.4; // 磁吸母座 PG1.5-5.0-2P-2.5PH-4.0H: 凸台 12.5x4.0 高出耳面 2 (=底壁厚, 外表面齐平), 耳总长 18.3 贴内底面, 胶封
vent_skin = 0.6;                        // 透气膜孔做成盲孔: 从壳内开 Ø3, 外表面留 0.6mm 薄皮 (密封). 以后要透气, 用小螺丝刀/钉子从里面捅穿即可, 不用电钻. 设 0 = 直接打通
vent_pos = [  0, 14];  vent_d = 3;        // 防水透气膜孔 (可选)
led_z    = 30;         led_d = 3.3;       // Ø3 亚克力导光柱

module half_cyl(r, h) {
  intersection() { cylinder(r=r, h=h); translate([-r,0,0]) cube([2*r, r, h]); }
}
module xz(y0, y1) { translate([0,y1,0]) rotate([90,0,0]) linear_extrude(y1-y0) children(); }
module rrect(w, h, r) { offset(r) offset(-r) square([w,h], center=true); }

module front_shell() {
  difference() {
    union() {
      difference() {
        half_cyl(R, H);
        translate([0,-1,t]) cylinder(r=R-t, h=H-2*t);
      }
      // 开口加厚框
      intersection() {
        half_cyl(R, H);
        difference() {
          translate([-R,0,0]) cube([2*R, fy, H]);
          translate([-R+fw,-1,fw]) cube([2*R-2*fw, fy+2, H-2*fw]);
        }
      }
      // 螺丝柱
      intersection() {
        half_cyl(R, H);
        for (p = boss_pos) translate([p[0],0,p[1]]) rotate([-90,0,0]) cylinder(d=boss_d, h=boss_h);
      }
      // 喇叭挡板 + 前腔底板 + 耳螺丝柱(在前腔一侧)
      intersection() {
        translate([0,0,t]) cylinder(r=R-t+0.01, h=H-2*t);
        union() {
          translate([-R, Yb, 70]) cube([2*R, 2, H-70]);
          // 前腔底板: 上表面从挡板处 z=76 向外倾斜到外壁处 z=72 (约 20 度), 水自己流向排水孔
          hull() {
            translate([-R, Yb, 70]) cube([2*R, 2.01, 6]);
            translate([-R, R-0.5, 70]) cube([2*R, 0.5, 2]);
          }
          for (sx = [-1,1]) translate([sx*ear_cc/2, Yb, spk_z]) rotate([-90,0,0]) cylinder(d=5.5, h=7, $fn=32);
        }
      }
      // 导光柱套管
      intersection() {
        half_cyl(R-0.5, H);
        translate([0, led_y0, led_z]) rotate([-90,0,0]) cylinder(d=6.5, h=R);
      }
    }
    // 密封槽
    translate([0,-0.01,H/2]) xz(0, gd)
      difference() { rrect(2*R-2*gi+gw, H-2*gi+gw, 5+gw/2); rrect(2*R-2*gi-gw, H-2*gi-gw, 5-gw/2); }
    // 热熔螺母孔
    for (p = boss_pos) translate([p[0],-0.01,p[1]]) rotate([-90,0,0]) cylinder(d=ins_d, h=ins_h);
    // 喇叭开口: 本体前段从后面穿过挡板, 安装耳贴在挡板后表面
    translate([-(spk_w/2+spk_clr), Yb-1, spk_z-(spk_h/2+spk_clr)]) cube([spk_w+2*spk_clr, 4, spk_h+2*spk_clr]);
    // 过线缺口 (v2.4.2)
    translate([-wire_w/2, Yb-1, spk_z+spk_h/2+spk_clr-0.01]) cube([wire_w, 4, wire_d+0.01]);
    // 耳螺丝底孔 (M2 自攻, 从后面拧入)
    for (sx = [-1,1]) translate([sx*ear_cc/2, Yb-0.01, spk_z]) rotate([-90,0,0]) cylinder(d=1.7, h=6, $fn=16);
    // 网罩孔 (径向) —— 圆形区域内
    for (zz = [74 : 4 : 116]) for (a = [-38 : 4.5 : 38]) {
      s = R * a * PI / 180;
      if (sqrt(s*s + (zz-spk_z)*(zz-spk_z)) <= grille_r)
        translate([0,0,zz]) rotate([0,0,90-a]) translate([R-t-2,0,0]) rotate([0,90,0]) cylinder(d=2.4, h=t+4, $fn=16);
    }
    // 排水孔: 孔底与底板最低处 (z=72) 齐平, 不存水
    for (a = [-27 : 4.5 : 27])
      translate([0,0,drain_z]) rotate([0,0,90-a]) translate([R-t-2,0,0]) rotate([0,90,0]) cylinder(d=2.4, h=t+4, $fn=16);
    // 导光孔
    translate([0, led_y0-1, led_z]) rotate([-90,0,0]) cylinder(d=led_d, h=R+5, $fn=32);
    // 底部: 按钮 / 磁吸充电 / 透气孔
    translate([btn_pos[0], btn_pos[1], -1]) cylinder(d=btn_d, h=t+2);
    translate([pogo_pos[0], pogo_pos[1], t/2]) cube([pogo_w, pogo_l, t+2], center=true);
    translate([vent_pos[0], vent_pos[1], vent_skin > 0 ? vent_skin : -1]) cylinder(d=vent_d, h=t+2, $fn=24);
  }
}

module back_plate() {
  difference() {
    union() {
      translate([-R, -bp_t, 0]) cube([2*R, bp_t, H]);
      // 半圆挂耳
      translate([0,0,H]) rotate([90,0,0]) intersection() {
        cylinder(r=tab_r, h=bp_t); translate([-tab_r,0,0]) cube([2*tab_r, tab_r, bp_t]);
      }
      // PCB 柱
      for (p = pcb_holes) translate([p[0],0,p[1]]) rotate([-90,0,0]) cylinder(d=5, h=so_h);
      // 电池限位筋
      for (zz = [bat_z0-1.5, bat_z0+bat_h+1]) translate([-20, 0, zz]) cube([40, 6, 1.5]);
      for (sx = [-1,1]) translate([sx*(bat_w/2+0.5) - (sx>0?0:1.5), 0, bat_z0+8]) cube([1.5, 6, bat_h-16]);
    }
    // 挂孔
    translate([0, 1, H+tab_r-11]) rotate([90,0,0]) cylinder(d=hook_d, h=bp_t+3);
    // 沉头螺丝孔
    for (p = boss_pos) translate([p[0],0,p[1]]) rotate([90,0,0]) {
      translate([0,0,-1]) cylinder(d=3.4, h=bp_t+2);
      translate([0,0,bp_t-1.8]) cylinder(d1=3.4, d2=6.6, h=1.81);
    }
    for (p = pcb_holes) translate([p[0],-1,p[1]]) rotate([-90,0,0]) cylinder(d=1.7, h=so_h+2, $fn=16);
  }
}

module dummies() {
  color("green") translate([-pcb_w/2, so_h, pcb_z0]) cube([pcb_w, 1.6, pcb_h]);
  color("silver") translate([-bat_w/2, 0.2, bat_z0]) cube([bat_w, 10, bat_h]);
  // 喇叭: 本体 + 安装耳
  color("dimgray") translate([-spk_w/2, Yb+spk_front-spk_dep, spk_z-spk_h/2]) cube([spk_w, spk_dep, spk_h]);
  color("dimgray") translate([-ear_span/2, Yb-ear_t, spk_z-ear_h/2]) cube([ear_span, ear_t, ear_h]);
  // 按钮 (壳内部分) 和磁吸座
  color("silver") translate([btn_pos[0], btn_pos[1], -1.8]) cylinder(d=14.5, h=1.8);
  color("silver") translate([btn_pos[0], btn_pos[1], 0]) cylinder(d=12, h=23);
  color("black")  translate([btn_pos[0]-6.5, btn_pos[1]-6.5, 23]) cube([13, 13, 15]);
  color("black")  translate([pogo_pos[0]-9.15, pogo_pos[1]-2, t]) cube([18.3, 4, 1]);
}

if (part == "front") front_shell();
else if (part == "back") back_plate();
else { color("white", 0.8) front_shell(); color("lightblue") back_plate(); dummies(); }
