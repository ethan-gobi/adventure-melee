// Cloud fighter code (m-ex). Four specials of this mod's own design (v99):
//   Neutral B  Anchor Plant    stab the sword into the floor; hold B to keep it planted, let go to vault over it.
//                              In the air: a downward stab that plants him on landing.
//   Side B     Shoulder Charge blade-first dash; light hits carry the opponent, then a final hit. Hold B to go farther.
//   Up B       Pole Vault      stab below, then spring upward off the sword. Helpless fall after.
//   Down B     Coat Parry      Marth's counter catch window, but no counter-hit: a caught hit puts him behind the attacker.
// Resolve (v102, this mod's own meter): 3 notches, gained only by a Coat Parry that catches a hit, the planted sword
// absorbing a projectile, or Shoulder Charge's final hit landing. No timer, no powered-up special: when full he flashes
// now and then, and the next hit he takes meets armor (no knockback below RESOLVE_ARMOR), which spends it. Reset on a lost stock.
// Marth's own code enters his counter states by number, so the table keeps exactly his 32 entries at 341-372; the counter
// catch (369, 371) is Marth's, the counter hit (370, 372) is replaced. Rows Cloud no longer reaches stay as Marth's.
// fighter_var: Marth's code uses ft_var1 (0x222c), so these use ft_var2-ft_var7:
//   2 air side B used, 3 parry frame counter, 4 parry placed, 5 Resolve notches, 6 percent last frame (x100), 7 flash timer
#include "../tools/m-ex/MexTK/include/mex.h"

#define V(a) ((void (*)(GOBJ *))(a))
#define INL static inline __attribute__((always_inline))
typedef union { int i; float f; } IF; // a float kept in an int state variable

#define ST_AP_STAB 341  // anim/script slot 295 SpecialNStart
#define ST_AP_HOLD 342  // 296 SpecialNLoop
#define ST_AP_VAULT 343 // 297 SpecialNEnd
#define ST_AP_AIR 344   // 299 SpecialAirNStart
#define ST_SC 345       // 303 SpecialS1
#define ST_SC_AIR 346   // 312 SpecialAirS1
#define ST_SC_END 347   // 304 SpecialS2Hi
#define ST_SC_END_AIR 348 // 313 SpecialAirS2Hi
#define ST_PV 349       // 321 SpecialHi
#define ST_PV_AIR 350   // 322 SpecialAirHi
#define ST_PARRY_HIT 370
#define ST_PARRY_HIT_AIR 372

// Anchor Plant
#define AP_HOLD_CHECK 14   // B still held on this frame of the stab: he keeps the sword planted
#define AP_STAB_LEN 32     // tap: the stab ends here (end lag)
#define AP_HOLD_MAX 90     // planted at most this long, then he vaults
#define AP_VAULT_X 1.2f
#define AP_VAULT_Y 2.6f
#define AP_VAULT_LEN 22    // then a normal fall
#define AP_AIR_START 6     // air: frames hanging before the plunge
#define AP_AIR_V0 -2.6f
#define AP_AIR_ACCEL 0.2f
#define AP_AIR_VMAX -4.0f
#define AP_AIR_MAX 50      // still airborne after this: normal fall
#define AP_AIR_LANDLAG 16.0f
// Shoulder Charge
#define SC_STARTUP 12
#define SC_SPEED 1.9f
#define SC_DASH 14         // tap
#define SC_DASH_MAX 26     // holding B
#define SC_END_LEN 22      // end state after a tap; +1 frame per 2 extra dash frames
#define SC_AIR_FALL 0.06f  // the air charge sinks slowly
// Pole Vault
#define PV_SPRING 8        // frame the spring starts
#define PV_RISE 3.9f       // v106: 3.4 -> 3.9 (user: up B too weak with his heavier stats); height about 41 -> 51
#define PV_DECEL 0.15f     // v106: 0.14 -> 0.15
#define PV_DRIFT 1.0f      // v106: 0.8 -> 1.0
#define PV_MAX 40          // then helpless fall
#define PV_LANDLAG 20.0f
// Coat Parry
#define PARRY_RANGE 45.0f  // attacker this far in front at most (centre to centre)
#define PARRY_BEHIND 14.0f // lands this far past the attacker's centre
#define PARRY_MAX_MOVE 60.0f
#define PARRY_EDGE 4.0f    // stays this far inside the floor's ends
#define PARRY_IASA 10
#define PARRY_LEN 22
// planted sword: absorb bubble on the blade (energy projectiles only, as Ness's PSI Magnet; nothing is reflected or healed)
#define AP_ABSORB_BONE 75   // the grip (v102: blade bone 76, 5 along, radius 7, sat too low for a standing laser)
#define AP_ABSORB_ALONG 0.0f
#define AP_ABSORB_RADIUS 12.0f
// Resolve
#define RESOLVE_MAX 3
#define RESOLVE_ARMOR 120.0f // knockback units, as Yoshi's double jump
#define RESOLVE_FLASH 120    // frames between flashes when full
#define RESOLVE_COLANIM 98   // the flash Marth's counter uses

INL FighterData *FD(GOBJ *f) { return f->userdata; }
INL int HeldB(FighterData *fd) { return (fd->input.held & PAD_BUTTON_B) != 0; }

INL void EnterState(GOBJ *fighter, int state)
{
    FighterData *fd = FD(fighter);
    ActionStateChange(0, 1, 0, fighter, state, 0, 0);
    Fighter_AdvanceScript(fighter);
    fd->state_var.state_var1 = 0; // frame counter
    fd->state_var.state_var2 = 0;
    fd->state_var.state_var3 = 0;
    fd->state_var.state_var4 = 0;
}

INL void LandOrFall(GOBJ *fighter)
{
    if (FD(fighter)->phys.air_state == 0)
        Fighter_EnterWait(fighter);
    else
        Fighter_EnterFall(fighter);
}

INL void ResolveGain(FighterData *fd)
{
    if (fd->fighter_var.ft_var5 < RESOLVE_MAX)
        fd->fighter_var.ft_var5++;
    if (fd->fighter_var.ft_var5 == RESOLVE_MAX)
        fd->fighter_var.ft_var7 = 0; // flash right away
}

void Ground_Phys(GOBJ *fighter) { Fighter_PhysGround_ApplyFriction(fighter); }
void Ground_Coll(GOBJ *fighter) { Fighter_CollGround_StopLedge(fighter); }
void Air_Coll(GOBJ *fighter) { Fighter_CollAir_IgnoreLedge(fighter, Fighter_EnterLanding); }
void Air_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    Fighter_PhysAir_ApplyGravityFastfall(fighter);
    Fighter_PhysAir_ApplyAerialDrift(fd);
}

// ---------------------------------------------------------------- Anchor Plant
void SpecialN(GOBJ *fighter)
{
    FD(fighter)->phys.self_vel_ground.X = 0;
    EnterState(fighter, ST_AP_STAB);
}

void SpecialAirN(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    fd->phys.self_vel.Y = 0.0f;
    EnterState(fighter, ST_AP_AIR);
}

INL void EnterPlanted(GOBJ *fighter)
{
    EnterState(fighter, ST_AP_HOLD);
    static AbsorbDesc desc = {AP_ABSORB_BONE, {AP_ABSORB_ALONG, 0, 0}, AP_ABSORB_RADIUS};
    Fighter_CreateAbsorb(fighter, &desc);
}

// a projectile absorbed by the planted sword (m-ex onabsorb)
void OnAbsorb(GOBJ *fighter) { ResolveGain(FD(fighter)); }

void APStab_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int t = ++fd->state_var.state_var1;
    if (t == AP_HOLD_CHECK && HeldB(fd))
    {
        EnterPlanted(fighter);
        return;
    }
    if (t >= AP_STAB_LEN)
        Fighter_EnterWait(fighter);
}

void APHold_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int t = ++fd->state_var.state_var1;
    if (!HeldB(fd) || t >= AP_HOLD_MAX)
    {
        Fighter_SetAirborne(fd);
        fd->phys.self_vel.X = AP_VAULT_X * fd->facing_direction;
        fd->phys.self_vel.Y = AP_VAULT_Y;
        EnterState(fighter, ST_AP_VAULT);
    }
}

void APVault_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (++fd->state_var.state_var1 >= AP_VAULT_LEN)
        Fighter_EnterFall(fighter);
}

void APAir_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (++fd->state_var.state_var1 >= AP_AIR_MAX)
        Fighter_EnterFall(fighter);
}

void APAir_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int t = fd->state_var.state_var1;
    fd->phys.self_vel.X *= 0.9f;
    if (t < AP_AIR_START)
        fd->phys.self_vel.Y *= 0.5f;
    else if (t == AP_AIR_START)
        fd->phys.self_vel.Y = AP_AIR_V0;
    else
    {
        float vy = fd->phys.self_vel.Y - AP_AIR_ACCEL;
        fd->phys.self_vel.Y = (vy < AP_AIR_VMAX) ? AP_AIR_VMAX : vy;
    }
}

void APAir_Land(GOBJ *fighter)
{ // landed during the plunge: planted if B is still held, otherwise landing lag
    FighterData *fd = FD(fighter);
    if (fd->state_var.state_var1 > AP_AIR_START && HeldB(fd))
    {
        Fighter_SetGrounded2(fd); // as Marth's own air-to-floor changes do (0x8007d7fc)
        fd->phys.self_vel_ground.X = 0;
        EnterPlanted(fighter);
        return;
    }
    Fighter_EnterSpecialLanding(fighter, 0, AP_AIR_LANDLAG);
}

void APAir_Coll(GOBJ *fighter) { Fighter_CollAir_IgnoreLedge(fighter, APAir_Land); }

// ---------------------------------------------------------------- Shoulder Charge
void SpecialS(GOBJ *fighter)
{
    FD(fighter)->phys.self_vel_ground.X = 0;
    EnterState(fighter, ST_SC);
}

void SpecialAirS(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (fd->fighter_var.ft_var2)
        return; // once per airtime (cleared on landing / ledge / hit, OnFrame)
    fd->fighter_var.ft_var2 = 1;
    fd->phys.self_vel.X *= 0.3f;
    fd->phys.self_vel.Y = 0.0f;
    EnterState(fighter, ST_SC_AIR);
}

void SCEnd_OnHit(GOBJ *fighter)
{ // the final hit landed: one notch per charge
    FighterData *fd = FD(fighter);
    if (fd->state_var.state_var3 == 0)
    {
        fd->state_var.state_var3 = 1;
        ResolveGain(fd);
    }
}

INL void SCToEnd(GOBJ *fighter, int dash)
{
    FighterData *fd = FD(fighter);
    int air = fd->phys.air_state != 0;
    EnterState(fighter, air ? ST_SC_END_AIR : ST_SC_END);
    fd->cb.OnGiveDamage = SCEnd_OnHit;
    fd->state_var.state_var2 = SC_END_LEN + (dash - SC_DASH) / 2;
}

void SC_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int t = ++fd->state_var.state_var1;
    if (t <= SC_STARTUP)
        return;
    int dash = t - SC_STARTUP;
    if (dash >= SC_DASH_MAX || (dash >= SC_DASH && !HeldB(fd)))
        SCToEnd(fighter, dash);
}

void SC_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (fd->state_var.state_var1 < SC_STARTUP)
    {
        Fighter_PhysGround_ApplyFriction(fighter);
        return;
    }
    fd->phys.self_vel_ground.X = SC_SPEED * fd->facing_direction;
    Fighter_PhysGround_ApplyVelocity(fighter);
}

void SCAir_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (fd->state_var.state_var1 < SC_STARTUP)
    {
        fd->phys.self_vel.X *= 0.85f;
        fd->phys.self_vel.Y = -SC_AIR_FALL * 2.0f;
        return;
    }
    fd->phys.self_vel.X = SC_SPEED * fd->facing_direction;
    fd->phys.self_vel.Y = -SC_AIR_FALL;
}

void SCAir_Land(GOBJ *fighter) { Fighter_EnterSpecialLanding(fighter, 0, 12.0f); }
void SCAir_Coll(GOBJ *fighter) { Fighter_CollAir_GrabBothLedgesWalljump(fighter, SCAir_Land); }

void SCEnd_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (++fd->state_var.state_var1 >= fd->state_var.state_var2)
        LandOrFall(fighter);
}

void SCEnd_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    fd->phys.self_vel_ground.X *= 0.8f;
    Fighter_PhysGround_ApplyVelocity(fighter);
}

void SCEndAir_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    fd->phys.self_vel.X *= 0.85f;
    Fighter_PhysAir_ApplyGravityFastfall(fighter);
}

// ---------------------------------------------------------------- Pole Vault
INL void PVStart(GOBJ *fighter, int state)
{
    FighterData *fd = FD(fighter);
    if (fd->phys.air_state == 0)
        fd->phys.self_vel_ground.X = 0;
    fd->phys.self_vel.X *= 0.5f;
    fd->phys.self_vel.Y = 0.0f;
    EnterState(fighter, state);
}

void SpecialHi(GOBJ *fighter) { PVStart(fighter, ST_PV); }
void SpecialAirHi(GOBJ *fighter) { PVStart(fighter, ST_PV_AIR); }

void PV_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int t = ++fd->state_var.state_var1;
    if (t == PV_SPRING)
    {
        if (fd->phys.air_state == 0)
            Fighter_SetAirborne(fd);
        fd->phys.self_vel.Y = PV_RISE;
    }
    if (t >= PV_MAX || (t > PV_SPRING + 4 && fd->phys.self_vel.Y <= 0.0f))
        Fighter_EnterSpecialFall(fighter, 1, 0, 0, 1.0f, PV_LANDLAG);
}

void PV_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int t = fd->state_var.state_var1;
    if (t < PV_SPRING)
    { // the stab below: he hangs in place (on the floor: friction)
        if (fd->phys.air_state == 0)
            Fighter_PhysGround_ApplyFriction(fighter);
        else
        {
            fd->phys.self_vel.X *= 0.8f;
            fd->phys.self_vel.Y = 0.0f;
        }
        return;
    }
    float vy = fd->phys.self_vel.Y - PV_DECEL;
    fd->phys.self_vel.Y = vy;
    float vx = fd->phys.self_vel.X * 0.9f + fd->input.lstick.X * 0.12f;
    if (vx > PV_DRIFT)
        vx = PV_DRIFT;
    if (vx < -PV_DRIFT)
        vx = -PV_DRIFT;
    fd->phys.self_vel.X = vx;
}

void PV_Land(GOBJ *fighter) { Fighter_EnterSpecialLanding(fighter, 0, PV_LANDLAG); }
void PV_Coll(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (fd->phys.air_state == 0)
        Fighter_CollGround_StopLedge(fighter);
    else if (fd->state_var.state_var1 <= PV_SPRING + 2)
        Fighter_CollAir_IgnoreLedge(fighter, PV_Land); // no landing straight back down while the spring starts
    else
        Fighter_CollAir_GrabBothLedgesWalljump(fighter, PV_Land);
}

// ---------------------------------------------------------------- Coat Parry
// Marth's catch (369/371) faces Cloud toward the hit and enters 370/372. Here, on the first frame, he slips past the
// nearest opponent in front of him (if any is within PARRY_RANGE) to PARRY_BEHIND past that opponent, turned to face them.
// On the floor he stays PARRY_EDGE inside his floor's ends; if that would not take him past the opponent he just turns.
// ft_var3 = parry frame counter, ft_var4 = this parry already placed him (cleared in OnFrame outside these states).
void ParryHit_Anim(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (fd->fighter_var.ft_var4 == 0)
    {
        fd->fighter_var.ft_var4 = 1;
        fd->fighter_var.ft_var3 = 0;
        ResolveGain(fd);
        float dir = fd->facing_direction;
        float best = PARRY_RANGE, ox = 0;
        int found = 0;
        for (int i = 0; i < 6; i++)
        {
            GOBJ *g = Fighter_GetGObj(i);
            if (g == 0 || g == fighter)
                continue;
            FighterData *od = g->userdata;
            if (od == 0)
                continue;
            float dx = (od->phys.pos.X - fd->phys.pos.X) * dir;
            float dy = od->phys.pos.Y - fd->phys.pos.Y;
            if (dx > -4.0f && dx < best && dy > -25.0f && dy < 25.0f)
            {
                best = dx;
                ox = od->phys.pos.X;
                found = 1;
            }
        }
        float move = 0;
        if (found)
        {
            float nx = ox + dir * PARRY_BEHIND;
            if (fd->phys.air_state == 0)
            {
                Vec3 l, r;
                GrColl_GetGroundLineEndLeft(fd->coll_data.ground_index, &l);
                GrColl_GetGroundLineEndRight(fd->coll_data.ground_index, &r);
                if (nx < l.X + PARRY_EDGE)
                    nx = l.X + PARRY_EDGE;
                if (nx > r.X - PARRY_EDGE)
                    nx = r.X - PARRY_EDGE;
            }
            if ((nx - ox) * dir >= 6.0f)
                move = nx - fd->phys.pos.X;
            if (move > PARRY_MAX_MOVE || move < -PARRY_MAX_MOVE)
                move = 0;
        }
        IF m;
        m.f = move;
        fd->state_var.state_var5 = m.i; // applied by the physics callback this frame
        fd->state_var.state_var6 = 1;
        fd->facing_direction = -dir; // turned round toward the attacker (or simply turned, with nowhere to go)
    }
    if (++fd->fighter_var.ft_var3 >= PARRY_LEN)
        LandOrFall(fighter);
}

void ParryHit_IASA(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    if (fd->fighter_var.ft_var3 < PARRY_IASA)
        return;
    if (fd->phys.air_state == 0)
        Fighter_IASACheck_AllGrounded(fighter);
    else
        Fighter_IASACheck_AllAerial(fighter);
}

INL float TakeMove(FighterData *fd)
{
    if (fd->state_var.state_var6 == 0)
        return 0.0f;
    fd->state_var.state_var6 = 0;
    IF m;
    m.i = fd->state_var.state_var5;
    return m.f;
}

void ParryHit_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    fd->phys.self_vel_ground.X = TakeMove(fd);
    Fighter_PhysGround_ApplyVelocity(fighter);
}

void ParryHitAir_Phys(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    fd->phys.self_vel.X = TakeMove(fd);
    fd->phys.self_vel.Y = (fd->fighter_var.ft_var3 < PARRY_IASA) ? 0.0f : fd->phys.self_vel.Y - 0.08f;
}

void ParryHit_Coll(GOBJ *fighter) { Fighter_CollGround_StopLedge(fighter); }
void ParryHitAir_Coll(GOBJ *fighter) { Fighter_CollAir_IgnoreLedge(fighter, Fighter_EnterLanding); }

// ---------------------------------------------------------------- every frame
void OnFrame(GOBJ *fighter)
{
    FighterData *fd = FD(fighter);
    int s = fd->state_id;
    if (fd->phys.air_state == 0 || s == ASID_CLIFFCATCH || s == ASID_CLIFFWAIT ||
        (s >= ASID_DAMAGEHI1 && s <= ASID_DAMAGEFLYROLL) || s == ASID_DAMAGEFALL)
        fd->fighter_var.ft_var2 = 0; // air side B available again
    if (s != ST_PARRY_HIT && s != ST_PARRY_HIT_AIR)
        fd->fighter_var.ft_var4 = 0;
    // Resolve
    int pct = (int)(fd->dmg.percent * 100.0f);
    if (s <= ASID_REBIRTHWAIT)
        fd->fighter_var.ft_var5 = 0; // lost a stock
    else if (fd->fighter_var.ft_var5 >= RESOLVE_MAX && pct > fd->fighter_var.ft_var6)
    { // took a hit while full: the armor took it, Resolve is spent
        fd->fighter_var.ft_var5 = 0;
        fd->dmg.armor = 0.0f;
    }
    fd->fighter_var.ft_var6 = pct;
    if (fd->fighter_var.ft_var5 >= RESOLVE_MAX)
    {
        fd->dmg.armor = RESOLVE_ARMOR;
        if (fd->fighter_var.ft_var7-- <= 0)
        {
            fd->fighter_var.ft_var7 = RESOLVE_FLASH;
            Fighter_ColAnim_Apply(fd, RESOLVE_COLANIM, 0);
        }
    }
}

// ---------------------------------------------------------------- state table (state 341 + index)
#define CAM V(0x800761C8)
__attribute__((used)) static struct FtState move_logic[] = {
    {295, 0x340211, 18, 0, APStab_Anim, 0, Ground_Phys, Ground_Coll, CAM},       // 341 Anchor Plant stab
    {296, 0x340211, 18, 0, APHold_Anim, 0, Ground_Phys, Ground_Coll, CAM},       // 342 Anchor Plant planted
    {297, 0x340611, 18, 0, APVault_Anim, 0, Air_Phys, Air_Coll, CAM},            // 343 Anchor Plant vault
    {299, 0x340611, 18, 0, APAir_Anim, 0, APAir_Phys, APAir_Coll, CAM},          // 344 Anchor Plant in the air
    {303, 0x340212, 19, 0, SC_Anim, 0, SC_Phys, Ground_Coll, CAM},               // 345 Shoulder Charge
    {312, 0x340612, 19, 0, SC_Anim, 0, SCAir_Phys, SCAir_Coll, CAM},             // 346 Shoulder Charge in the air
    {304, 0x340212, 19, 0, SCEnd_Anim, 0, SCEnd_Phys, Ground_Coll, CAM},         // 347 Shoulder Charge end
    {313, 0x340612, 19, 0, SCEnd_Anim, 0, SCEndAir_Phys, Air_Coll, CAM},         // 348 Shoulder Charge end in the air
    {321, 0x340213, 20, 0, PV_Anim, 0, PV_Phys, PV_Coll, CAM},                   // 349 Pole Vault from the floor
    {322, 0x340613, 20, 0, PV_Anim, 0, PV_Phys, PV_Coll, CAM},                   // 350 Pole Vault in the air
    // 351-368: Marth's rows, no longer reached (kept so 369-372 stay at their numbers)
    {305, 0x340212, 19, 0, V(0x801377B0), V(0x80137810), V(0x80137870), V(0x801378D4), CAM}, // 351
    {306, 0x340212, 19, 0, V(0x80137B34), V(0x80137B94), V(0x80137BF4), V(0x80137C50), CAM}, // 352
    {307, 0x340212, 19, 0, V(0x80137B34), V(0x80137B94), V(0x80137BF4), V(0x80137C50), CAM}, // 353
    {308, 0x340212, 19, 0, V(0x80137B34), V(0x80137B94), V(0x80137BF4), V(0x80137C50), CAM}, // 354
    {309, 0x340212, 19, 0, V(0x80137ECC), V(0x80137F2C), V(0x80137F30), V(0x80137F8C), CAM}, // 355
    {310, 0x340212, 19, 0, V(0x80137ECC), V(0x80137F2C), V(0x80137F30), V(0x80137F8C), CAM}, // 356
    {311, 0x340212, 19, 0, V(0x80137ECC), V(0x80137F2C), V(0x80137F30), V(0x80137F8C), CAM}, // 357
    {312, 0x340612, 19, 0, V(0x80137558), V(0x801375B8), V(0x80137618), V(0x8013767C), CAM}, // 358
    {313, 0x340612, 19, 0, V(0x801377B0), V(0x80137810), V(0x80137870), V(0x801378D4), CAM}, // 359
    {314, 0x340612, 19, 0, V(0x801377B0), V(0x80137810), V(0x80137870), V(0x801378D4), CAM}, // 360
    {315, 0x340612, 19, 0, V(0x80137B34), V(0x80137B94), V(0x80137BF4), V(0x80137C50), CAM}, // 361
    {316, 0x340612, 19, 0, V(0x80137B34), V(0x80137B94), V(0x80137BF4), V(0x80137C50), CAM}, // 362
    {317, 0x340612, 19, 0, V(0x80137B34), V(0x80137B94), V(0x80137BF4), V(0x80137C50), CAM}, // 363
    {318, 0x340612, 19, 0, V(0x80137ECC), V(0x80137F2C), V(0x80137F30), V(0x80137F8C), CAM}, // 364
    {319, 0x340612, 19, 0, V(0x80137ECC), V(0x80137F2C), V(0x80137F30), V(0x80137F8C), CAM}, // 365
    {320, 0x340612, 19, 0, V(0x80137ECC), V(0x80137F2C), V(0x80137F30), V(0x80137F8C), CAM}, // 366
    {321, 0x340213, 20, 0, V(0x801382E8), V(0x801383A8), V(0x80138638), V(0x801388B4), CAM}, // 367
    {322, 0x340613, 20, 0, V(0x80138348), V(0x801384F0), V(0x8013873C), V(0x80138940), CAM}, // 368
    {323, 0x340214, 21, 0, V(0x80138AA8), V(0x80138C20), V(0x80138C28), V(0x80138CC0), CAM}, // 369 counter catch (Marth's)
    {324, 0x340214, 21, 0, ParryHit_Anim, ParryHit_IASA, ParryHit_Phys, ParryHit_Coll, CAM},        // 370 Coat Parry
    {325, 0x340614, 21, 0, V(0x80138B64), V(0x80138C24), V(0x80138C5C), V(0x80138CFC), CAM}, // 371 counter catch, air
    {326, 0x340614, 21, 0, ParryHit_Anim, ParryHit_IASA, ParryHitAir_Phys, ParryHitAir_Coll, CAM},  // 372 Coat Parry, air
};

// Down B: no SpecialLw / SpecialAirLw here, so Marth's own entries stay (they enter his catch, 369 / 371). v100 wrapped them
// in a call through a pointer, which did nothing in game.
