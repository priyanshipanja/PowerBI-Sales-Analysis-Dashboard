(function () {
  const fmtUSD = (v) => "$" + Number(v || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const fmtInt = (v) => Number(v || 0).toLocaleString("en-US");

  const slYear = document.getElementById("sl-year");
  const slRegion = document.getElementById("sl-region");
  const slSegment = document.getElementById("sl-segment");
  const slCategory = document.getElementById("sl-category");
  const slShip = document.getElementById("sl-ship");
  let slicersPopulated = false;

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".report-page").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`page-${btn.dataset.page}`).classList.add("active");
    });
  });

  [slYear, slRegion, slSegment, slCategory, slShip].forEach((el) => {
    el.addEventListener("change", loadDashboard);
  });

  document.getElementById("btn-reset").addEventListener("click", () => {
    [slYear, slRegion, slSegment, slCategory, slShip].forEach((el) => (el.value = "All"));
    loadDashboard();
  });

  async function loadDashboard() {
    const q = new URLSearchParams({
      year: slYear.value,
      region: slRegion.value,
      segment: slSegment.value,
      category: slCategory.value,
      ship_mode: slShip.value,
    });
    const data = await (await fetch(`/api/dashboard?${q.toString()}`)).json();

    if (!slicersPopulated) {
      populateSelect(slYear, data.slicers.years, "All Years");
      populateSelect(slRegion, data.slicers.regions, "All Regions");
      populateSelect(slSegment, data.slicers.segments, "All Segments");
      populateSelect(slCategory, data.slicers.categories, "All Categories");
      populateSelect(slShip, data.slicers.ship_modes, "All Ship Modes");
      slicersPopulated = true;
    }

    const k = data.kpis;
    document.getElementById("k-sales").textContent = fmtUSD(k.total_sales);
    document.getElementById("k-profit").textContent = fmtUSD(k.total_profit);
    document.getElementById("k-margin").textContent = `${k.margin_pct.toFixed(2)}%`;
    document.getElementById("k-orders").textContent = fmtInt(k.total_orders);
    document.getElementById("k-rows").textContent = `${fmtInt(k.filtered_rows)} order lines`;
    document.getElementById("k-ship").textContent = `${k.avg_ship_days.toFixed(2)} days`;

    document.getElementById("k2-disc").textContent = `${k.avg_discount_pct.toFixed(1)}%`;
    document.getElementById("k2-loss-cnt").textContent = fmtInt(k.loss_items);
    document.getElementById("k2-loss-amt").textContent = fmtUSD(k.loss_amount);
    document.getElementById("k2-prof-pct").textContent = `${k.profitable_pct.toFixed(1)}%`;

    document.getElementById("k3-cust").textContent = fmtInt(k.active_customers);
    document.getElementById("k3-spc").textContent = fmtUSD(k.sales_per_customer);
    document.getElementById("k3-aov").textContent = fmtUSD(k.aov);
    document.getElementById("k3-units").textContent = fmtInt(k.total_units);

    drawMonthlyChart(data.monthly);
    drawDonutChart(data.by_category);
    drawHorizBar("c-subcat", data.by_subcategory.map((r) => ({ label: r.Sub_Category, val: r.Profit })));
    drawHorizBar("c-states", data.by_state.map((r) => ({ label: r.State, val: r.Sales })));
    drawDiscountChart(data.by_discount);

    renderRegionTable(data.by_region);
    renderDiscountTable(data.by_discount);
    renderProductsTable(data.top_products);
    renderShipTable(data.by_ship_mode);
    renderCustomersTable(data.top_customers);
  }

  function populateSelect(sel, items, allLabel) {
    sel.innerHTML = `<option value="All">${allLabel}</option>`;
    items.forEach((v) => {
      const opt = document.createElement("option");
      opt.value = v;
      opt.textContent = v;
      sel.appendChild(opt);
    });
  }

  function drawMonthlyChart(rows) {
    const c = document.getElementById("c-monthly");
    const ctx = c.getContext("2d");
    const w = c.width, h = c.height;
    ctx.clearRect(0, 0, w, h);
    if (!rows.length) return;

    const maxVal = Math.max(100, ...rows.map((r) => r.Sales)) * 1.12;
    const padL = 62, padR = 16, padT = 18, padB = 30;
    const pw = w - padL - padR, ph = h - padT - padB;

    ctx.strokeStyle = "rgba(232,232,232,0.85)";
    ctx.fillStyle = "#696969";
    ctx.font = "11px sans-serif";
    for (let i = 0; i <= 4; i++) {
      const y = padT + (ph / 4) * i;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
      const lbl = "$" + Math.round(maxVal * (1 - i / 4) / 1000) + "k";
      ctx.fillText(lbl, 8, y + 4);
    }

    const stepX = rows.length > 1 ? pw / (rows.length - 1) : 0;

    // Area fill (Zomato Soft Crimson Blush)
    ctx.fillStyle = "rgba(226, 55, 68, 0.14)";
    ctx.beginPath();
    rows.forEach((r, i) => {
      const x = padL + i * stepX;
      const y = padT + ph - (r.Sales / maxVal) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.lineTo(padL + (rows.length - 1) * stepX, padT + ph);
    ctx.lineTo(padL, padT + ph);
    ctx.closePath(); ctx.fill();

    // Sales line (Zomato Red #E23744)
    ctx.strokeStyle = "#E23744"; ctx.lineWidth = 2.6; ctx.beginPath();
    rows.forEach((r, i) => {
      const x = padL + i * stepX, y = padT + ph - (r.Sales / maxVal) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();

    // Profit line (Zomato Green #267E3E)
    ctx.strokeStyle = "#267E3E"; ctx.lineWidth = 2.2; ctx.beginPath();
    rows.forEach((r, i) => {
      const x = padL + i * stepX, y = padT + ph - (Math.max(0, r.Profit) / maxVal) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();

    ctx.fillStyle = "#1C1C1C";
    rows.forEach((r, i) => {
      if (i % Math.max(1, Math.floor(rows.length / 6)) === 0) {
        ctx.fillText(r.Year_Month, padL + i * stepX - 18, h - 8);
      }
    });
  }

  function drawDonutChart(cats) {
    const c = document.getElementById("c-category");
    const ctx = c.getContext("2d");
    const w = c.width, h = c.height;
    ctx.clearRect(0, 0, w, h);
    const total = cats.reduce((s, r) => s + r.Sales, 0) || 1;
    const colors = ["#E23744", "#1C1C1C", "#267E3E"];
    const cx = 135, cy = h / 2, rOut = 88, rIn = 48;

    let angle = -Math.PI / 2;
    cats.forEach((row, i) => {
      const slice = (row.Sales / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.arc(cx, cy, rOut, angle, angle + slice);
      ctx.arc(cx, cy, rIn, angle + slice, angle, true);
      ctx.closePath();
      ctx.fillStyle = colors[i % colors.length];
      ctx.fill();
      angle += slice;

      // Legend on right
      const ly = 65 + i * 52;
      ctx.fillStyle = colors[i % colors.length];
      ctx.fillRect(260, ly, 14, 14);
      ctx.fillStyle = "#1C1C1C";
      ctx.font = "bold 13px sans-serif";
      ctx.fillText(row.Category, 282, ly + 12);
      ctx.font = "12px monospace";
      ctx.fillStyle = "#696969";
      ctx.fillText(`${fmtUSD(row.Sales)} (${((row.Sales / total) * 100).toFixed(1)}%)`, 282, ly + 28);
    });
  }

  function drawHorizBar(canvasId, items) {
    const c = document.getElementById(canvasId);
    const ctx = c.getContext("2d");
    const w = c.width, h = c.height;
    ctx.clearRect(0, 0, w, h);
    if (!items.length) return;

    const minV = Math.min(0, ...items.map((i) => i.val));
    const maxV = Math.max(1, ...items.map((i) => i.val));
    const span = maxV - minV || 1;
    const padL = 120, padR = 75, padT = 12, padB = 12;
    const pw = w - padL - padR, ph = h - padT - padB;
    const zeroX = padL + ((0 - minV) / span) * pw;
    const rowH = ph / items.length;

    ctx.strokeStyle = "#1C1C1C"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(zeroX, padT); ctx.lineTo(zeroX, h - padB); ctx.stroke();

    ctx.font = "11px sans-serif";
    items.forEach((it, idx) => {
      const y = padT + idx * rowH + 2;
      const bh = Math.max(6, rowH - 5);
      const valW = (Math.abs(it.val) / span) * pw;
      const x = it.val >= 0 ? zeroX : zeroX - valW;

      ctx.fillStyle = it.val < 0 ? "#CB202D" : "#E23744";
      ctx.fillRect(x, y, valW, bh);

      ctx.fillStyle = "#1C1C1C";
      ctx.textAlign = "right";
      ctx.fillText(it.label.slice(0, 16), padL - 8, y + bh * 0.78);

      ctx.textAlign = "left";
      ctx.fillStyle = "#696969";
      ctx.fillText("$" + Math.round(it.val).toLocaleString(), (it.val >= 0 ? zeroX + valW : zeroX) + 6, y + bh * 0.78);
    });
    ctx.textAlign = "left";
  }

  function drawDiscountChart(rows) {
    const c = document.getElementById("c-discount");
    const ctx = c.getContext("2d");
    const w = c.width, h = c.height;
    ctx.clearRect(0, 0, w, h);
    if (!rows.length) return;

    const minM = Math.min(-45, ...rows.map((r) => r.Margin_Pct));
    const maxM = Math.max(35, ...rows.map((r) => r.Margin_Pct));
    const span = maxM - minM || 1;
    const padL = 48, padR = 20, padT = 22, padB = 38;
    const pw = w - padL - padR, ph = h - padT - padB;
    const zeroY = padT + (maxM / span) * ph;

    ctx.strokeStyle = "#1C1C1C"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(padL, zeroY); ctx.lineTo(w - padR, zeroY); ctx.stroke();

    const slotW = pw / rows.length;
    const barW = slotW * 0.52;
    ctx.font = "bold 12px sans-serif";
    rows.forEach((r, i) => {
      const cx = padL + i * slotW + (slotW - barW) / 2;
      const barH = (Math.abs(r.Margin_Pct) / span) * ph;
      const y = r.Margin_Pct >= 0 ? zeroY - barH : zeroY;

      ctx.fillStyle = r.Margin_Pct >= 0 ? "#267E3E" : "#E23744";
      ctx.fillRect(cx, y, barW, barH);

      ctx.fillStyle = "#1C1C1C";
      ctx.textAlign = "center";
      ctx.fillText(`${r.Margin_Pct.toFixed(1)}%`, cx + barW / 2, r.Margin_Pct >= 0 ? y - 6 : y + barH + 14);
      ctx.font = "11px sans-serif";
      ctx.fillText(r.Discount_Bucket.split(" ")[0], cx + barW / 2, h - 10);
      ctx.font = "bold 12px sans-serif";
    });
    ctx.textAlign = "left";
  }

  function renderRegionTable(rows) {
    document.getElementById("tbl-region").innerHTML = rows.map((r) => `
      <tr>
        <td><strong>${r.Region}</strong></td>
        <td>${fmtUSD(r.Sales)}</td>
        <td class="${r.Profit >= 0 ? "pos" : "neg"}">${fmtUSD(r.Profit)}</td>
        <td>${r.Margin_Pct.toFixed(2)}%</td>
        <td>${fmtInt(r.Orders)}</td>
      </tr>`).join("");
  }

  function renderDiscountTable(rows) {
    document.getElementById("tbl-discount").innerHTML = rows.map((r) => `
      <tr>
        <td><strong>${r.Discount_Bucket}</strong></td>
        <td>${fmtInt(r.Line_Items)}</td>
        <td>${fmtUSD(r.Sales)}</td>
        <td class="${r.Profit >= 0 ? "pos" : "neg"}">${fmtUSD(r.Profit)}</td>
        <td class="${r.Margin_Pct >= 0 ? "pos" : "neg"}">${r.Margin_Pct.toFixed(2)}%</td>
      </tr>`).join("");
  }

  function renderProductsTable(rows) {
    document.getElementById("tbl-products").innerHTML = rows.map((r) => `
      <tr>
        <td>${r.Category}</td>
        <td>${r.Sub_Category}</td>
        <td>${r.Product_Name}</td>
        <td>${fmtUSD(r.Sales)}</td>
        <td class="${r.Profit >= 0 ? "pos" : "neg"}">${fmtUSD(r.Profit)}</td>
        <td>${fmtInt(r.Quantity)}</td>
      </tr>`).join("");
  }

  function renderShipTable(rows) {
    document.getElementById("tbl-ship").innerHTML = rows.map((r) => `
      <tr>
        <td><strong>${r.Ship_Mode}</strong></td>
        <td>${fmtInt(r.Orders)}</td>
        <td>${r.Avg_Days.toFixed(2)} days</td>
        <td>${fmtUSD(r.Sales)}</td>
      </tr>`).join("");
  }

  function renderCustomersTable(rows) {
    document.getElementById("tbl-customers").innerHTML = rows.map((r) => `
      <tr>
        <td><code>${r.Customer_ID}</code></td>
        <td><strong>${r.Customer_Name}</strong></td>
        <td>${r.Segment}</td>
        <td>${fmtUSD(r.Sales)}</td>
        <td class="${r.Profit >= 0 ? "pos" : "neg"}">${fmtUSD(r.Profit)}</td>
        <td>${fmtInt(r.Orders)}</td>
        <td>${fmtInt(r.Units)}</td>
      </tr>`).join("");
  }

  async function loadMeasures() {
    const res = await (await fetch("/api/measures")).json();
    document.getElementById("tbl-dax").innerHTML = (res.measures || []).map((m) => `
      <tr>
        <td>${m.displayFolder}</td>
        <td><strong>${m.name}</strong></td>
        <td><code>${m.expression}</code></td>
        <td>${m.formatString}</td>
        <td>${m.description}</td>
      </tr>`).join("");
  }

  loadDashboard();
  loadMeasures();
})();
