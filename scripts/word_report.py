"""Small OOXML writer for the course report. Uses only stdlib and Pillow."""
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile,ZIP_DEFLATED
from PIL import Image
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
class Report:
    def __init__(self):self.blocks=[];self.media=[]
    def text(self,t,bold=False):
        return '<w:r><w:rPr><w:rFonts w:ascii="SimSun" w:eastAsia="宋体"/>'+('<w:b/><w:sz w:val="28"/>' if bold else '<w:sz w:val="24"/>')+'</w:rPr><w:t xml:space="preserve">'+escape(str(t))+'</w:t></w:r>'
    def paragraph(self,t,level=None):
        style='' if level is None else '<w:outlineLvl w:val="'+str(max(0,level-1))+'"/>'
        self.blocks.append('<w:p><w:pPr><w:spacing w:after="100" w:line="400" w:lineRule="exact"/>'+style+'</w:pPr>'+self.text(t,level is not None)+'</w:p>')
    def add_heading(self,t,level):self.paragraph(t,level)
    def add_page_break(self):self.blocks.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
    def table(self,headers,rows):
        n=len(headers);width=9000//n
        borders=''.join('<w:'+edge+' w:val="single" w:sz="4" w:color="A9BBB2"/>' for edge in ['top','bottom','left','right','insideH','insideV'])
        self.blocks.append('<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/><w:tblBorders>'+borders+'</w:tblBorders></w:tblPr><w:tblGrid>'+('<w:gridCol w:w="'+str(width)+'"/>')*n+'</w:tblGrid>')
        for i,row in enumerate([headers]+list(rows)):
            self.blocks.append('<w:tr><w:trPr><w:cantSplit/>'+('<w:tblHeader/>' if i==0 else '')+'</w:trPr>')
            for value in row:
                self.blocks.append('<w:tc><w:tcPr><w:tcW w:w="'+str(width)+'" w:type="dxa"/></w:tcPr>');self.paragraph(value);self.blocks.append('</w:tc>')
            self.blocks.append('</w:tr>')
        self.blocks.append('</w:tbl><w:p/>')
    def picture(self,path,width):
        with Image.open(path) as im:w,h=im.size
        cx=int(width*360000);cy=cx*h//w;idx=len(self.media)+1;self.media.append(Path(path))
        self.blocks.append(f'<w:p><w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{idx}" name="Figure {idx}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="Figure"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="img{idx}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
    def save(self,path):
        def rel(i,t,target):return f'<Relationship Id="{i}" Type="{R}/{t}" Target="{target}"/>'
        def rels(body):return f'<Relationships xmlns="{P}">{body}</Relationships>'
        names=f'xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
        section='<w:sectPr><w:footerReference w:type="default" r:id="footer"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1250" w:bottom="1250" w:left="1370" w:right="1370" w:footer="720"/></w:sectPr>'
        types='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="png" ContentType="image/png"/><Default Extension="xml" ContentType="application/xml"/>'
        with ZipFile(path,'w',ZIP_DEFLATED) as z:
            z.writestr('[Content_Types].xml',types+'<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
            z.writestr('_rels/.rels',rels(rel('doc','officeDocument','word/document.xml')))
            z.writestr('word/document.xml',f'<w:document {names}><w:body>'+''.join(self.blocks)+section+'</w:body></w:document>')
            z.writestr('word/footer1.xml',f'<w:ftr xmlns:w="{W}"><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:fldSimple w:instr="PAGE"/></w:p></w:ftr>')
            relationships=rel('footer','footer','footer1.xml')
            for i,img in enumerate(self.media,1):
                target=f'media/image{i}.png';z.write(img,'word/'+target);relationships+=rel('img'+str(i),'image',target)
            z.writestr('word/_rels/document.xml.rels',rels(relationships))
