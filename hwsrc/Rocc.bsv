package Rocc;

import ConfigReg::*;
import RegIf::*;
import RoccDec::*;
import RoccRegs::*;

typedef struct {
  Bool memPort;
} RoccCfg deriving (Bits, Eq);

interface RoccIfc#(numeric type aw, numeric type dw, numeric type queueDepth);
  interface RegIf#(aw, dw) regs;
  (* always_ready *) method Bool irq;
endinterface

module mkRocc#(RoccCfg cfg)(RoccIfc#(aw, dw, queueDepth))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 8, aw), Add#(_w0, 32, dw));

  RoccRegsIfc#(aw, dw) r <- mkRoccRegs;
  Integer nQ = valueOf(queueDepth);
  Bit#(16) nq16 = fromInteger(nQ);

  Reg#(Bit#(32)) accR   <- mkConfigReg(0);
  Reg#(Bit#(32)) respR  <- mkConfigReg(0);
  Reg#(Bit#(5))  rdR    <- mkConfigReg(0);
  Reg#(Bool)     respVR <- mkConfigReg(False);
  Reg#(Bool)     illR   <- mkConfigReg(False);

  Reg#(Bool)     cmdP[2] <- mkCReg(2, False);
  Reg#(Bit#(8))  cmdV[2] <- mkCReg(2, 0);

  (* no_implicit_conditions, fire_when_enabled *)
  rule drive_regs;
    r.arch_id_in(32'h0600_008B);
    r.cap_in({ 15'b0, pack(cfg.memPort), nq16 });
    r.version_in(32'h0001_0000);
    r.resp_data_in(respR);
    r.sts_in({ 24'b0, rdR, pack(illR), 1'b0, pack(respVR) });
  endrule

  rule step_rocc (cmdP[0]);
    cmdP[0] <= False;
    Bit#(8) c = cmdV[0];
    if (c == 8'h02) begin
      respVR <= False;
      illR   <= False;
    end else if (c == 8'h01) begin
      let d = decodeRocc(r.inst_word);
      Bool validOp = tpl_1(d);
      Bit#(3) funct = tpl_2(d);
      Bool xd = tpl_3(d);
      Bit#(5) rd = tpl_4(d);
      if (!validOp) begin
        illR   <= True;
        respVR <= False;
      end else begin
        Bit#(32) nextAcc = (funct == 0) ? r.rs1_val + r.rs2_val
                         : (funct == 1) ? accR + r.rs1_val
                         : (r.rs1_val ^ r.rs2_val);
        accR   <= nextAcc;
        respR  <= nextAcc;
        rdR    <= rd;
        illR   <= False;
        respVR <= xd;
      end
    end
  endrule

  interface RegIf regs;
    method ActionValue#(RegRsp#(dw)) access(RegReq#(aw, dw) req);
      Bit#(8) a = truncate(req.addr);
      if (req.write && r.ctrl[0] == 1'b1) begin
        Bit#(32) v = truncate(req.wdata);
        if (a == 8'h10 && v[7:0] != 0) begin
          cmdP[1] <= True;
          cmdV[1] <= v[7:0];
        end
      end
      let rsp <- r.regs.access(req);
      return rsp;
    endmethod
  endinterface

  method Bool irq = respVR && (r.ctrl[1] == 1'b1);
endmodule

endpackage
