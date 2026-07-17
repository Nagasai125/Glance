from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

# Initialize presentation
prs = Presentation()

# Define slide layouts
title_slide_layout = prs.slide_layouts[0]
content_slide_layout = prs.slide_layouts[1]

# Slide 1: Title
slide1 = prs.slides.add_slide(title_slide_layout)
title1 = slide1.shapes.title
subtitle1 = slide1.placeholders[1]
title1.text = "Agent-Driven Persona Dashboards"
subtitle1.text = "Scaling Insights Across 11 BIRD-Bench Datasets\nGenerated in 3 Minutes"

# Slide 2: The Challenge
slide2 = prs.slides.add_slide(content_slide_layout)
title2 = slide2.shapes.title
title2.text = "The Challenge"
content2 = slide2.shapes.placeholders[1]
text_frame = content2.text_frame
text_frame.text = "Handling diverse schemas across 11 databases."
p = text_frame.add_paragraph()
p.text = "Databases range from Finance and Formula 1 to Toxicology."
p.level = 1
p = text_frame.add_paragraph()
p.text = "Manual dashboard creation is unscalable."
p.level = 1
p = text_frame.add_paragraph()
p.text = "Need tailored views for different leadership roles."
p.level = 1

# Slide 3: The Solution
slide3 = prs.slides.add_slide(content_slide_layout)
title3 = slide3.shapes.title
title3.text = "The Integrated Solution"
content3 = slide3.shapes.placeholders[1]
text_frame = content3.text_frame
text_frame.text = "Automated End-to-End Analytics Pipeline:"
p = text_frame.add_paragraph()
p.text = "Data Extraction: Domain-specific SQL queries flatten complex schemas."
p.level = 1
p = text_frame.add_paragraph()
p.text = "Heuristic Mapping: Auto-fills visualization specs by detecting column types (numeric, date, category)."
p.level = 1
p = text_frame.add_paragraph()
p.text = "Component Generation: Outputs pure React + D3.js JSX files."
p.level = 1

# Slide 4: Persona Configurations
slide4 = prs.slides.add_slide(content_slide_layout)
title4 = slide4.shapes.title
title4.text = "Tailored Leadership Views"
content4 = slide4.shapes.placeholders[1]
text_frame = content4.text_frame
text_frame.text = "Dashboards are dynamically adjusted based on Persona:"

p = text_frame.add_paragraph()
p.text = "CEO (Executive Overview): Focus on volume metrics, unique entities, trends, and distributions."
p.level = 1

p = text_frame.add_paragraph()
p.text = "CFO (Financial Analysis): Focus on inflows/outflows, margins, ROI, and cost breakdown."
p.level = 1

p = text_frame.add_paragraph()
p.text = "CTO (Operational Metrics): Focus on error rates, latency, uptime, and test coverage."
p.level = 1

# Slide 5: The Results
slide5 = prs.slides.add_slide(content_slide_layout)
title5 = slide5.shapes.title
title5.text = "Results: Instant Output"
content5 = slide5.shapes.placeholders[1]
text_frame = content5.text_frame
text_frame.text = "Successfully generated 33 Production-Ready Dashboards"

p = text_frame.add_paragraph()
p.text = "11 Databases processed automatically."
p.level = 1
p = text_frame.add_paragraph()
p.text = "3 Personas assigned correctly per DB."
p.level = 1
p = text_frame.add_paragraph()
p.text = "Zero missing values or JS crashes due to graceful data handling."
p.level = 1
p = text_frame.add_paragraph()
p.text = "Delivered instantly as React .jsx components ready for UI integration."
p.level = 1

# Save the presentation
prs.save("Persona_Dashboards_Presentation.pptx")
print("Presentation generated successfully at: Persona_Dashboards_Presentation.pptx")
