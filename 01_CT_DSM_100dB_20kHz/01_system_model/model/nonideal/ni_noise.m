function samples = ni_noise(A,B,p,n,count)
% 连续白噪声的精确每拍状态协方差；不能先除以 OSR 再注入。
dim=size(A,1);samples=zeros(dim,count);
if n.inputNoise_nVrtHz==0,return;end
L=B*B.'*(n.inputNoise_nVrtHz*1e-9)^2*p.fs/2;
h=1/32;F=expm(A*h);E=expm([A L;zeros(dim) -A.']*h);
Qstep=E(1:dim,dim+1:end)*F.';Q=zeros(dim);
for j=1:32,Q=F*Q*F.'+Qstep;end
Q=(Q+Q.')/2;[V,D]=eig(Q);d=diag(D);
assert(min(d)>-1e-10*max(d),'Noise covariance is not positive semidefinite.');
stream=RandStream('mt19937ar','Seed',n.seed+3);
samples=V*diag(sqrt(max(d,0)))*randn(stream,dim,count);
end
