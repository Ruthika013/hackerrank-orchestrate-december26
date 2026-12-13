"""Create a client-facing PDF from measured repository data and generated plans."""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, PageBreak, Spacer, Table,
    TableStyle, KeepTogether, Flowable,
)

ORANGE=colors.HexColor('#E87932')
CREAM=colors.HexColor('#FFF8F0')
CHARCOAL=colors.HexColor('#292522')
BEIGE=colors.HexColor('#F1E6D8')
GREEN=colors.HexColor('#54866A')
RED=colors.HexColor('#C75B52')
MUTED=colors.HexColor('#766D65')
WHITE=colors.white


def _txt(value):
    value=str(value if value is not None else '')
    return escape(value.replace('—','-').replace('–','-').replace('’',"'").replace('“','"').replace('”','"').replace('·',' / '))


class BudgetBars(Flowable):
    """Simple vector bar chart; values are actual requested/allocated amounts."""
    def __init__(self,values,width=165*mm,height=38*mm):
        super().__init__(); self.values=values; self.width=width; self.height=height
    def draw(self):
        c=self.canv; maxv=max([float(v or 0) for _,v,_ in self.values] or [1]) or 1
        y=self.height-9*mm
        for label,value,color in self.values:
            value=float(value or 0); c.setFillColor(CHARCOAL); c.setFont('Helvetica',8); c.drawString(0,y+2*mm,label[:26])
            x=45*mm; w=105*mm*value/maxv
            c.setFillColor(BEIGE); c.roundRect(x,y,w if w else 1,4*mm,2*mm,fill=1,stroke=0)
            c.setFillColor(color); c.roundRect(x,y,w if w else 1,4*mm,2*mm,fill=1,stroke=0)
            c.setFillColor(MUTED); c.setFont('Helvetica',8); c.drawRightString(self.width,y+2*mm,'${:,.2f}'.format(value))
            y-=10*mm


def build_client_report(data:dict)->bytes:
    """Return a multi-page, printable PDF. No predictions are created here."""
    buffer=BytesIO(); page_w,page_h=A4
    left=17*mm; right=17*mm; top=20*mm; bottom=17*mm
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Brand',parent=styles['Normal'],fontName='Helvetica-Bold',fontSize=13,textColor=ORANGE,leading=16,spaceAfter=8))
    styles.add(ParagraphStyle(name='CoverTitle',parent=styles['Title'],fontName='Helvetica-Bold',fontSize=28,leading=32,textColor=CHARCOAL,alignment=TA_LEFT,spaceAfter=9))
    styles.add(ParagraphStyle(name='Section',parent=styles['Heading1'],fontName='Helvetica-Bold',fontSize=16,leading=20,textColor=CHARCOAL,spaceBefore=8,spaceAfter=7,keepWithNext=True))
    styles.add(ParagraphStyle(name='Subsection',parent=styles['Heading2'],fontName='Helvetica-Bold',fontSize=10,leading=13,textColor=ORANGE,spaceBefore=8,spaceAfter=4,keepWithNext=True))
    styles.add(ParagraphStyle(name='BodySmall',parent=styles['BodyText'],fontName='Helvetica',fontSize=8.5,leading=12,textColor=CHARCOAL,spaceAfter=6))
    styles.add(ParagraphStyle(name='Tiny',parent=styles['BodyText'],fontName='Helvetica',fontSize=7,leading=9,textColor=MUTED))
    styles.add(ParagraphStyle(name='MetricValue',parent=styles['Normal'],fontName='Helvetica-Bold',fontSize=14,textColor=CHARCOAL,alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='MetricLabel',parent=styles['Normal'],fontName='Helvetica',fontSize=7.2,textColor=MUTED,alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='Cell',parent=styles['Normal'],fontName='Helvetica',fontSize=7,leading=9,textColor=CHARCOAL))
    styles.add(ParagraphStyle(name='CellHeader',parent=styles['Normal'],fontName='Helvetica-Bold',fontSize=7,leading=9,textColor=WHITE))

    def para(text,style='BodySmall'):
        return Paragraph(_txt(text),styles[style])
    def money(value):
        try:return '${:,.2f}'.format(float(value or 0))
        except (ValueError,TypeError):return 'Not available'
    def section(title,description=None):
        result=[Paragraph(_txt(title),styles['Section'])]
        if description:result.append(para(description))
        return result
    def make_table(headers,rows,widths=None):
        matrix=[[Paragraph(_txt(h),styles['CellHeader']) for h in headers]]
        matrix.extend([[Paragraph(_txt(v),styles['Cell']) for v in row] for row in rows])
        t=Table(matrix,colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0),CHARCOAL),('TEXTCOLOR',(0,0),(-1,0),WHITE),
            ('ROWBACKGROUNDS',(0,1),(-1,-1),[WHITE,CREAM]),('GRID',(0,0),(-1,-1),.3,BEIGE),
            ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),
            ('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),
            ('BOTTOMPADDING',(0,0),(-1,-1),5),
        ]))
        return t

    class OranzaDocTemplate(BaseDocTemplate):
        def __init__(self,filename,**kwargs):
            super().__init__(filename,pagesize=A4,leftMargin=left,rightMargin=right,topMargin=top,bottomMargin=bottom,**kwargs)
            frame=Frame(left,bottom,page_w-left-right,page_h-top-bottom,id='normal',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
            self.addPageTemplates(PageTemplate(id='report',frames=frame,onPage=self.decorate))
        def decorate(self,canvas,doc):
            canvas.saveState()
            if doc.page>1:
                canvas.setStrokeColor(BEIGE); canvas.line(left,page_h-13*mm,page_w-right,page_h-13*mm)
                canvas.setFont('Helvetica-Bold',8); canvas.setFillColor(ORANGE); canvas.drawString(left,page_h-10*mm,'ORANZA')
                canvas.setFont('Helvetica',7); canvas.setFillColor(MUTED); canvas.drawRightString(page_w-right,page_h-10*mm,_txt(data.get('campaign_name') or 'Marketing Intelligence Studio'))
            canvas.setStrokeColor(BEIGE); canvas.line(left,12*mm,page_w-right,12*mm)
            canvas.setFont('Helvetica',7); canvas.setFillColor(MUTED)
            canvas.drawString(left,8*mm,'Smarter Campaigns. Better Decisions.')
            canvas.drawRightString(page_w-right,8*mm,'Page {}'.format(doc.page))
            canvas.restoreState()

    doc=OranzaDocTemplate(buffer,title='ORANZA Client Campaign Report',author='ORANZA Marketing Intelligence Studio')
    story=[]
    story += [Spacer(1,20*mm),Paragraph('ORANZA',styles['Brand']),
              Paragraph('Marketing Intelligence Studio',styles['Subsection']),
              Spacer(1,9*mm),Paragraph('Campaign intelligence report',styles['CoverTitle']),
              para('Smarter Campaigns. Better Decisions.'),Spacer(1,6*mm)]
    details=[['Prepared for',_txt(data.get('client_name') or 'Client')],['Campaign',_txt(data.get('campaign_name') or 'All campaigns')],['Generated',_txt(data.get('generated_at',''))],['Request evidence date range',_txt(data.get('date_range') or 'All available request dates')]]
    meta=Table([[para(k,'Tiny'),Paragraph(v,styles['BodySmall'])] for k,v in details],colWidths=[48*mm,105*mm],hAlign='LEFT')
    meta.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),CREAM),('BOX',(0,0),(-1,-1),.5,BEIGE),('INNERGRID',(0,0),(-1,-1),.3,BEIGE),('LEFTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),2)]))
    story.extend([meta,Spacer(1,12*mm)])
    summary=data['summary']
    metrics=[('Requests',str(summary['requests'])),('Plans',f"{summary['plans']} / {summary['requests']}"),('Allocated',money(summary['allocated_budget_usd'])),('Evaluator passes',str(summary['evaluation_pass']))]
    metric_table=Table([[Paragraph(_txt(value),styles['MetricValue']) for _,value in metrics],[Paragraph(_txt(label),styles['MetricLabel']) for label,_ in metrics]],colWidths=[(page_w-left-right)/4]*4)
    metric_table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),CREAM),('BOX',(0,0),(-1,-1),.5,BEIGE),('INNERGRID',(0,0),(-1,-1),.4,BEIGE),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
    story.extend([metric_table,Spacer(1,7*mm),Paragraph('Executive summary',styles['Section'])])
    story.append(para(f"This report covers {summary['requests']} requests across {summary['campaigns']} campaigns. The generated plans allocate {money(summary['allocated_budget_usd'])}; {money(summary['unallocated_budget_usd'])} remains unallocated across plans that exist. The evaluator recorded {summary['evaluation_pass']} PASS and {summary['evaluation_fail']} FAIL verdicts."))
    share=(100*summary['allocated_budget_usd']/summary['requested_budget_usd']) if summary['requested_budget_usd'] else None
    if share is not None:story.append(para(f"Budget observation: generated plans assign {share:.1f}% of the filtered requested budget. The remaining requested amount includes both recorded unallocated amounts and requests without a generated plan."))
    story.append(para('Evaluator verdicts check the documented output structure and budget reconciliation rules. They do not guarantee business performance or prove a causal effect.'))
    story.append(PageBreak())

    selected=set(data.get('sections') or [])
    if 'campaign' in selected:
        story+=section('Campaign overview','Request budgets come from the supplied CSV. Campaign names and ad catalog details come from the campaign brief and SQLite archive.')
        if data.get('brief'):story.append(para(data['brief'][:2800]))
        story.append(make_table(['Campaign','Requests','Plans','Requested','Allocated','Unallocated'],[[x['name'],str(x['requests']),str(x['planned_cases']),money(x['requested_budget_usd']),money(x['allocated_budget_usd']),money(x['unallocated_budget_usd'])] for x in data.get('campaigns',[])] or [['No matching campaign records','0','0','-','-','-']], [42*mm,17*mm,15*mm,29*mm,29*mm,29*mm]))
        story.append(BudgetBars([('Requested budget',summary['requested_budget_usd'],BEIGE),('Allocated budget',summary['allocated_budget_usd'],ORANGE),('Unallocated in plans',summary['unallocated_budget_usd'],GREEN)]))
        story.append(para(f"Requests: {summary['requests']} | Plans available: {summary['plans']} | Latest request cutoff: {summary.get('latest_as_of') or 'not available'}",'Tiny'))
    if 'allocations' in selected:
        story+=section('Advertisement allocation','The allocation records below are copied from generated output.csv. They show the selected ad, scope, and assigned amount; reasons and evidence IDs are included where available.')
        rows_data=[[r['case_id'],r['ad_variant_id'],r['scope_id'],money(r['amount']),r['evidence_ids']] for r in data.get('allocations',[])]
        story.append(make_table(['Case','Advertisement','Scope','Budget','Evidence references'],rows_data or [['-','No generated allocations','-','-','-']], [24*mm,29*mm,30*mm,24*mm,59*mm]))
        if data.get('rationales'):
            story.append(Paragraph('Planner rationale',styles['Subsection']))
            for text in data['rationales'][:12]:story.append(para(text,'Tiny'))
    if 'performance' in selected:
        story+=section('Performance analytics','Cost per outcome is calculated as delivery spend divided by the settled count for the named event. Events remain separate because an order, install, and other outcomes are not interchangeable.')
        perf=data.get('performance',[])
        observed_cpo=[x for x in perf if x['cost_per_outcome'] is not None]
        if observed_cpo:
            story.append(Paragraph('Observed cost per outcome by event',styles['Subsection']))
            story.append(BudgetBars([(f"{x['campaign_id']} / {x['event']}",x['cost_per_outcome'],ORANGE) for x in observed_cpo[:8]]))
        story.append(make_table(['Campaign','Outcome event','Spend','Settled outcomes','Cost / outcome'],[[x['campaign_id'],x['event'],money(x['spend_usd']),str(x['outcomes']),money(x['cost_per_outcome']) if x['cost_per_outcome'] is not None else 'Unavailable'] for x in perf] or [['-','No settled event rows','-','-','-']], [35*mm,48*mm,25*mm,30*mm,28*mm]))
        story.append(para('These are observed historical delivery records, not a forecast. CPO means cost per outcome here; it is only cost per order when the event itself is an order.','Tiny'))
    if 'ab_testing' in selected:
        story+=section('A/B testing','The archive records experiment arm assignments and changed elements. A winning version is named only when a valid comparable result exists; this application does not calculate statistical significance.')
        story.append(make_table(['Comparison','Arm','Changed element','Delivery','Reported'],[[x['comparison_id'],x['arm_id'],x['changed_element'],x['delivery_id'],x['reported_on']] for x in data.get('tests',[])] or [['-','No matching completed assignments','-','-','-']], [28*mm,20*mm,55*mm,30*mm,33*mm]))
        story.append(Paragraph('Observed outcomes by assigned arm',styles['Subsection']))
        story.append(make_table(['Comparison','Arm','Event','Spend','Outcomes','Cost / outcome'],[[x['comparison_id'],x['arm_id'],x['event'],money(x['spend_usd']),str(x['outcomes']),money(x['cost_per_outcome']) if x['cost_per_outcome'] is not None else 'Unavailable'] for x in data.get('test_results',[])] or [['-','No settled arm outcomes','-','-','-','-']], [25*mm,18*mm,43*mm,25*mm,25*mm,30*mm]))
        for finding in data.get('comparisons',[]):story.append(para(f"{finding['comparison_id']} / {finding['event']}: {finding['descriptive_observation']}",'Tiny'))
    if 'video' in selected:
        story+=section('Video analytics','Observed playback and CTA counts from the supplied video segment table. These records are descriptive and are not used to invent a creative ranking.')
        story.append(make_table(['Campaign','Ad','Time window (ms)','Starts','Ends','CTA clicks','Reported'],[[x['campaign_id'],x['ad_id'],f"{x['segment_start_ms']}-{x['segment_end_ms']}",str(x['playbacks_at_start']),str(x['playbacks_at_end']),str(x['cta_clicks']),x['reported_on']] for x in data.get('videos',[])] or [['-','No matching video records','-','-','-','-','-']], [23*mm,18*mm,32*mm,20*mm,20*mm,20*mm,33*mm]))
    if 'validation' in selected:
        story+=section('Validation summary','Case verdicts are copied from the existing evaluator output. The evaluator checks output shape, case coverage, budget reconciliation, scoped eligibility, ad eligibility, and evidence references.')
        story.append(make_table(['Case','Plan','Evaluator'],[[r['case_id'],r['plan_status'],r['evaluator_status']] for r in data.get('cases',[])] or [['-','No matching requests','Not evaluated']], [60*mm,45*mm,60*mm]))
    if 'methodology' in selected:
        story+=section('Methodology','The planner reads the request cutoff, campaign scopes, campaign ads, delivery records, settled outcomes, secondary limits, ad limits, completed experiment assignments, and selected video segment records. It applies deterministic allocation rules in code/budget_optimizer.py.')
        story.append(para('For cost_per_outcome requests, supported candidates are ranked by observed spend divided by settled qualifying outcomes. For max_confirmed_outcomes, candidates are ranked by settled outcomes. For net_value, the planner uses request-provided contribution terms where present and only allocates a positive projected contribution. Candidates must have settled outcomes and a secondary metric that meets the request limit. Scope and ad spending caps restrict amounts.'))
        story.append(para('SQLite inputs are opened read-only by the Flask application. Report date filters apply to request as_of dates and observed delivery dates; outcome evidence must be reported and settled by the selected cutoff.'))
    if 'limitations' in selected:
        story+=section('Limitations','No machine-learning model is used. The forecasting module returns a historical mean only with at least five comparable settled observations. Creative fatigue is a descriptive CTR screen. Risk flags are rule-based. The evaluator does not test statistical significance or guarantee campaign lift. Missing evidence remains unavailable rather than imputed.')
        story.append(para('Sources used: marketing_requests.csv, campaign briefs, output.csv, the supplied SQLite datasets, and code/evaluation/evaluation.md. Local compute cost was not measured.'))
    doc.build(story)
    return buffer.getvalue()
