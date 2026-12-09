"""RoCC behavioral testbench: custom0 issue/resp_valid, illegal op reject, xd=0 no response."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs") or {}
qd = int(k.get("queueDepth", 4))
mp = bool(k.get("memPort", True))

(out / f"Rocc{label}Tb.bsv").write_text(f'''package Rocc{label}Tb;

import ConfigReg::*;
import RegIf::*;
import Rocc::*;

(* synthesize *)
module mkRocc{label}Tb(Empty);
  RoccIfc#(8, 32, {qd}) dut <- mkRocc(RoccCfg {{ memPort: {str(mp).title()} }});
  Reg#(Bit#(8)) step <- mkConfigReg(0);
  Reg#(Bool) bad <- mkConfigReg(False);
  Reg#(Bool) irqObs <- mkConfigReg(False);
  Reg#(Bit#(16)) wdCyc <- mkConfigReg(0);

  rule watchdog;
    wdCyc <= wdCyc + 1;
    if (wdCyc > 500) begin $display("FAIL TIMEOUT RoccTb"); $finish(1); end
  endrule

  rule obs_irq;
    irqObs <= dut.irq;
  endrule

  rule run;
    Bool failNow = False;
    case (step)
      0: noAction;
      1: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h3, wstrb: 4'hF }});
      end
      2: begin
        // Illegal opcode (0x33) -> ill=1, resp_valid=0
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'h0000_42B3, wstrb: 4'hF }});
      end
      3: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h10, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      6: begin
        let st <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        if (st.rdata[0] != 1'b0 || st.rdata[2] != 1'b1) begin $display("FAIL ill rocc st=%08h", st.rdata); failNow = True; end
      end
      7: begin
        // custom0 with xd=1 (bit 14), rd=5 (bits 11:7), funct=0
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'h0000_428B, wstrb: 4'hF }});
      end
      8: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h08, write: True, wdata: 32'd12, wstrb: 4'hF }});
      end
      9: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h0C, write: True, wdata: 32'd30, wstrb: 4'hF }});
      end
      10: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h10, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      13: begin
        let rd <- dut.regs.access(RegReq {{ addr: 8'h14, write: False, wdata: 0, wstrb: 4'hF }});
        let st <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        if (!irqObs || rd.rdata != 32'd42 || st.rdata[0] != 1'b1 || st.rdata[7:3] != 5'd5) begin
          $display("FAIL rocc rd=%08h st=%08h irq=%b", rd.rdata, st.rdata, irqObs); failNow = True;
        end
      end
      default: if (step >= 15) begin
        if (bad || failNow) $finish(1);
        else begin $display("PASS RoccTb"); $finish(0); end
      end
    endcase
    if (failNow) bad <= True;
    step <= step + 1;
  endrule
endmodule

endpackage
''', encoding="utf-8", newline="\n")
